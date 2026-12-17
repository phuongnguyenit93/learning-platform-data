# Xác định mục tiêu, nhịp độ và kỹ năng cần sử dụng

> **Trọng tâm bài học:** Chuyển ý định trải nghiệm thành mục tiêu, chuỗi nhịp và cơ hội sử dụng kỹ năng có thể kiểm tra trong màn nhà kính. **Nguyên tắc cốt lõi:** Tách điều kiện gameplay đã xác nhận khỏi giả thuyết người chơi hiểu; dùng sơ đồ để tìm thiếu sót logic, nhưng chỉ quan sát bản dựng thật mới cung cấp bằng chứng về nhịp độ và trải nghiệm.

## Mục tiêu học tập

1. Chuyển một ý tưởng cảm tính như “màn mở đầu dễ hiểu, có nhịp” thành mục tiêu có hành vi quan sát được và cách kiểm tra tương ứng.
2. Tách động từ điều khiển, quy tắc của cơ chế, kỹ năng người chơi và điều kiện tiến trình.
3. Dựng chuỗi nhịp giới thiệu–thử áp dụng–kết hợp mà không vô tình đưa kiến thức bắt buộc vào một nhánh có thể bỏ qua.
4. Ước lượng nhịp độ theo các loại yêu cầu khác nhau, thay vì coi diện tích hoặc số lượng vật thể là thước đo khó duy nhất.
5. Dùng sơ đồ và bộ kiểm tra trừu tượng để tìm đường tắt sai thứ tự, trạng thái mắc kẹt và cổng hoàn thành thiếu điều kiện.
6. Lập kế hoạch blockout và quan sát lượt chơi thật, ghi rõ điều gì mới chỉ là giả thuyết hoặc dữ liệu tổng hợp.

Một màn chơi không bắt đầu bằng danh sách phòng cần xây. Nó bắt đầu bằng một lời hứa: người chơi sẽ làm được việc gì, phải đưa ra những quyết định nào, và vì sao chuỗi việc đó đáng để chơi.

Trong bài này, ta thiết kế một màn nhà kính rất nhỏ. Robot làm vườn cần tưới hai luống cây rồi xác nhận bàn giao. Không có chiến đấu, mất vật phẩm hay đồng hồ buộc người chơi phải nhanh. Bài toán vẫn đủ để học cách đặt mục tiêu, giới thiệu thao tác, kiểm tra khả năng áp dụng, tạo một khoảng lắng và kết hợp những điều đã giới thiệu vào thử thách cuối.

Điểm cần phân biệt ngay từ đầu: **mục tiêu thiết kế**, **điều kiện thắng trong phần mềm** và **bằng chứng người chơi hiểu** là ba thứ khác nhau. Một biến trong chương trình có thể xác nhận luống đã được tưới; nó không thể tự xác nhận người chơi cảm thấy thỏa mãn hoặc đã thành thạo.

## 1. Bối cảnh và kiến thức đầu vào

Kiến thức đầu vào: vòng lặp cập nhật, đầu vào theo hành động, trạng thái trò chơi, phát hiện tương tác cơ bản, camera và HUD. Mã minh họa dùng JavaScript với mảng, `Map`, `Set` và phép toán bit. Không cần thư viện ngoài hoặc tài khoản dịch vụ.

Bạn không cần học hết thuật toán đồ thị trước khi bắt đầu. Có thể vẽ sơ đồ và theo dõi bằng tay, rồi dùng chương trình để kiểm tra những sửa đổi mà mắt dễ bỏ sót.

## 2. Viết mục tiêu theo ba lớp

### 2.1. Mục tiêu trải nghiệm không phải điều kiện thắng

“Màn này vui và giúp người mới tự tin” là ý định hợp lý, nhưng chưa đủ để người dựng màn biết phải làm gì. Nó thiếu bối cảnh, hành động, phạm vi và bằng chứng.

Thử viết thành ba lớp:

| Lớp | Ví dụ của màn nhà kính | Cách kiểm tra phù hợp |
| --- | --- | --- |
| Ý định trải nghiệm | Người mới thấy việc điều khiển có thể dự đoán và biết mình đang tiến bộ | Quan sát, hỏi lại trải nghiệm, đối chiếu hành vi trong lượt chơi |
| Hành vi muốn tạo điều kiện | Đi đến mục tiêu nhìn thấy; nhận biết đối tượng có thể dùng; tự áp dụng lại ở vị trí khác | Nhiệm vụ cụ thể, quan sát lựa chọn, ghi rõ trợ giúp đã dùng |
| Điều kiện hệ thống | `bedA` và `bedB` đã được xác nhận tưới; người chơi dùng bàn giao | Kiểm thử trạng thái, sự kiện và cổng hoàn thành |

Không đưa các lớp vào một biến tên `playerUnderstands`. Tên biến đó khiến dữ liệu dễ bị diễn giải quá mức. Trong một nguyên mẫu, tên như `usePromptPresented` hoặc `bedAConfirmed` trung thực hơn.

“Một lần tương tác thành công” cũng có thể xuất hiện do thử ngẫu nhiên. Nếu muốn biết người chơi hiểu, tạo một cơ hội áp dụng độc lập ở bối cảnh hơi khác và quan sát cách họ quyết định; đừng âm thầm thay điều kiện thắng để suy ra ý định của họ.

### 2.2. Công thức cho một mục tiêu đủ dùng

Một mục tiêu thiết kế ngắn có thể trả lời năm câu hỏi:

- **Ai, trong trạng thái đầu vào nào?** Người mới đã qua menu và có thể xem lại gợi ý điều khiển.
- **Làm gì?** Tưới hai luống được đánh nhãn A và B, rồi bàn giao.
- **Trong điều kiện nào?** Camera từ trên xuống; nước không cạn; luống không hỏng nếu thử sai; không bắt buộc giới hạn thời gian.
- **Hệ thống xác nhận bằng gì?** Hai cờ tiến trình, chữ xác nhận từng luống, bộ đếm `2/2` và điều kiện mở bàn giao.
- **Nhà thiết kế sẽ quan sát gì?** Nhận ra mục tiêu tiếp theo, phân biệt vật thể dùng được, áp dụng ở luống B và tìm lại nhiệm vụ sau khi tạm dừng.

Đây không phải một công thức chứng minh màn hay. Nó là cách làm cho bất đồng trở nên cụ thể. Hai người có thể tranh luận xem nên bỏ gợi ý ở luống B hay giữ gợi ý theo yêu cầu, thay vì chỉ nói “chưa cuốn”.

### 2.3. Viết tiêu chí trước khi chọn số

Một tiêu chí có ích phải chỉ ra cách thu thập và cách diễn giải. Ví dụ:

> Với người chưa chơi bản này, quan sát lần đầu đến luống B: họ chọn hành động nào trước, có mở gợi ý hay hỏi người hướng dẫn không, và trạng thái hệ thống lúc đó là gì?

Câu trên chưa gắn tỷ lệ thành công tùy tiện. Khi nhóm có dữ liệu thăm dò, có thể đặt mục tiêu như “phần lớn người thử hoàn thành tác vụ mà không cần lời nhắc ngoài trò chơi”, nhưng phải định nghĩa rõ “hoàn thành”, “lời nhắc” và tập người thử. Một nhóm nhỏ không đại diện cho toàn bộ người chơi.

Số giây thiết kế không tự trở thành thời hạn của người chơi. Nếu giả thuyết là đoạn đầu khoảng 15 giây, người cần 40 giây vẫn phải có đường tiến triển hợp lệ, trừ khi việc quản lý thời gian chính là cơ chế đã được lựa chọn và hỗ trợ rõ ràng.

## 3. Phân biệt động từ, cơ chế, kỹ năng và tri thức

Bốn khái niệm thường bị gom thành “gameplay”:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Động từ | Người chơi có thể yêu cầu nhân vật làm gì? | Di chuyển, dùng đối tượng, mở sổ nhiệm vụ |
| Cơ chế | Luật nào biến yêu cầu thành thay đổi? | Chỉ tưới khi đúng luống, trong tầm và hành động được chấp nhận |
| Kỹ năng | Người chơi phải phối hợp hoặc quyết định điều gì? | Tiếp cận đúng vị trí, nhận ra gợi ý, dừng rồi dùng |
| Tri thức | Người chơi cần biết điều gì đúng trong thế giới? | Luống khô cần tưới; đã tưới không phải tưới lại |

Một nút “Dùng” không tương đương một kỹ năng. Cùng nút đó có thể tưới, đọc biển hoặc bàn giao, nhưng mỗi đối tượng có điều kiện và phản hồi khác nhau. Ngược lại, người chơi có thể thực hiện cùng một hành động qua bàn phím, tay cầm hoặc phương án đầu vào thay thế.

Trong bản đầu, giới hạn tập kỹ năng cốt lõi ở hai nhóm:

- `move`: di chuyển đến vị trí có ý nghĩa và điều chỉnh để đứng ổn định.
- `use`: nhận biết đối tượng khả dụng, gửi một yêu cầu dùng và nhận ra kết quả.

Việc đọc mục tiêu, nhớ tiến trình và định hướng vẫn tồn tại. Ta không tuyên bố chỉ có hai tải nhận thức. Ta chỉ chọn hai nhóm được theo dõi rõ trong sơ đồ để bài tập nhỏ và có thể kiểm tra bằng tay.

### 3.1. Lập phụ thuộc thay vì đếm số nút bấm

Để hoàn thành luống B, người chơi phải có cơ hội gặp cả ba ý:

1. Không phải cứ giữ hướng là robot tự dùng vật thể.
2. Không phải cứ nhấn Dùng ở đâu cũng tưới được.
3. Cần đi đến vùng phù hợp, rồi dùng khi gợi ý hợp lệ.

Nếu kiểm tra thứ ba xuất hiện trước khi hai ý đầu được giới thiệu, màn đang kiểm tra kiến thức ngoài hợp đồng. Điều đó có thể chủ ý ở màn nâng cao, nhưng không phù hợp với bản nhập môn này.

Phụ thuộc không nhất thiết là chuỗi tuyến tính dài. Khi nhiều thứ độc lập, có thể cho học theo thứ tự tự chọn. Tuy nhiên, điểm kết hợp phải hoạt động đúng với mọi thứ tự được phép; không được chỉ kiểm tra con đường nhà thiết kế thường đi.

### 3.2. Kỹ năng đầu vào phải là giả định có thể bác bỏ

“Người chơi chắc biết cần analog trái để đi” là giả định, không phải sự thật phổ quát. Bản dựng phải:

- Hiển thị hướng dẫn theo cấu hình đầu vào hiện tại, không gắn cứng ký hiệu một thiết bị.
- Cho xem lại mục tiêu và thao tác đã giới thiệu.
- Không biến một nhánh trang trí thành nơi duy nhất có lời giải thích cốt lõi.
- Ghi riêng việc dùng hỗ trợ thay vì tự động coi đó là thất bại.
- Kiểm tra lối tiếp cận bằng các phương án điều khiển mà sản phẩm hứa hỗ trợ.

Hướng dẫn đầu vào của Xbox nhấn mạnh các phương án vận hành thay thế, không chỉ việc đổi nhãn nút. Trong bài này, hệ quả thiết kế là giữ cửa sổ tương tác đủ linh hoạt cho cơ chế đã chọn và không dựng chuỗi bắt buộc phải nhấn đồng thời chỉ vì bản bàn phím của người làm chạy tốt. Đó là định hướng cần xác minh trong bản dựng, không phải chứng nhận khả năng tiếp cận. [Xbox XAG 107: Input](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-107-input).

## 4. Từ bản tóm tắt một trang đến chuỗi nhịp chơi

### 4.1. Bản tóm tắt màn “Hai luống trước giờ bàn giao”

Tên là bối cảnh kể chuyện, **không** tạo đồng hồ đếm ngược.

| Mục | Quyết định của nguyên mẫu |
| --- | --- |
| Vai trò | Robot chăm vườn, không có chiến đấu hoặc sát thương |
| Mục tiêu bắt buộc | Tưới đủ A và B, rồi xác nhận tại bàn giao |
| Điều kiện khởi đầu | Hai luống khô, robot ở cửa vào, chưa có cờ tưới nào |
| Nguồn nước | Không cạn trong màn nhập môn |
| Thao tác mới được dạy | Tiếp cận và dùng đối tượng |
| Điều không dạy trong màn này | Nhảy, chế tạo, quản lý tài nguyên hữu hạn, né chướng ngại theo thời gian |
| Sai sót được phép | Dùng ngoài tầm không đổi tiến trình; có thể thử lại không mất vật phẩm |
| Phần tùy chọn | Ban công quan sát nhà kính; không chứa kỹ năng hoặc vật phẩm bắt buộc |
| Kết thúc | Nguồn trạng thái cục bộ xác nhận hai luống và yêu cầu bàn giao |
| Hỗ trợ | Xem lại nhiệm vụ, nhãn không phụ thuộc màu, gợi ý thao tác theo thiết bị |

“Nguồn trạng thái cục bộ” chỉ nghĩa là một bộ điều khiển tiến trình có thẩm quyền trong trò chơi chơi đơn, không phải dịch vụ mạng.

### 4.2. Mỗi nhịp phải trả lời một câu hỏi thiết kế

Một *beat* là đoạn trải nghiệm có ý nghĩa, không nhất thiết là một phòng. Một sân có thể chứa hai nhịp; một hành lang dài có thể không tạo ra nhịp mới.

| ID | Vai trò | Việc người chơi làm | Điều cần quan sát sau này |
| --- | --- | --- | --- |
| `entry` | Định hướng | Nhìn mục tiêu hai luống và lối đi đầu | Có nhận ra việc cần làm không? |
| `move-intro` | Giới thiệu | Đi trên đoạn rộng, ít nhiễu | Có điều khiển được hướng và dừng không? |
| `move-check` | Áp dụng riêng | Đi tới một đích mới, không có thao tác mới | Có chuyển mục tiêu được không? |
| `use-intro` | Giới thiệu | Thử Dùng tại bảng mô phỏng, thấy chấp nhận hoặc từ chối | Có phân biệt yêu cầu với kết quả không? |
| `use-check` | Áp dụng riêng | Tưới luống A bằng quy tắc đã gặp | Có nhận ra `1/2` và luống đã xong không? |
| `rest` | Khoảng lắng | Xem mục tiêu B, có thể đọc lại nhiệm vụ | Có khoảng chuẩn bị trước phần kết hợp không? |
| `lookout` | Tùy chọn | Quan sát nhà kính rồi quay về tuyến chính | Có hiểu đây là nhánh không bắt buộc không? |
| `combine` | Kết hợp | Tìm đường ngắn đến B, tiếp cận và tưới | Có phối hợp di chuyển và dùng đúng bối cảnh không? |
| `exit` | Xác nhận kết quả | Bàn giao sau `2/2` | Kết thúc có rõ và dựa trên trạng thái thật không? |

Không có khẳng định rằng lượt đầu đến một node đã chứng minh hiểu biết. Các node chỉ là những cơ hội trải nghiệm mà bản thiết kế dự kiến cung cấp.

### 4.3. Vì sao chọn thứ tự này?

**Tách điều khiển khỏi tương tác lúc đầu.** Nếu người mới vừa học hướng di chuyển, vừa đọc vật thể, vừa bị một vật cản di động thúc ép, một lần sai khó chẩn đoán. Ta không biết họ chưa hiểu quy tắc hay chưa điều khiển được robot.

**Giữ cùng ngữ pháp phản hồi.** Luống A và B có nhãn riêng nhưng cùng quy tắc hiển thị trạng thái khô/đã tưới, cùng ngưỡng dùng và cùng loại xác nhận. Phần kết hợp thay đổi bố cục và mục tiêu, không bí mật thay luật.

**Khoảng lắng nằm trước thử thách kết hợp.** Nó là cơ hội xem lại tiến trình, không phải một đoạn video không thể bỏ qua. Một người đã quen có thể đi qua; một người cần đọc có thể dừng lâu.

**Nhánh phụ chỉ thêm quan sát.** Nếu ban công có hướng dẫn Dùng duy nhất, người bỏ qua nhánh sẽ gặp một kiểm tra không có chuẩn bị. Nhánh phụ có thể củng cố hoặc thưởng khám phá, nhưng không được bí mật mang phụ thuộc bắt buộc trong màn này.

**Cổng cuối dùng sự thật gameplay.** Đi ngang luống B không đủ; thấy hoạt ảnh tưới cũng chưa đủ nếu hành động bị từ chối. Chỉ kết quả đã xác nhận mới đặt cờ.

### 4.4. Sơ đồ nhịp và nhánh

```mermaid
flowchart TD
    E["Cửa vào: biết mục tiêu A và B"] --> M["Giới thiệu di chuyển"]
    M --> MC["Áp dụng di chuyển riêng"]
    MC --> U["Giới thiệu hành động Dùng"]
    U --> A["Tưới A: xác nhận bedA"]
    A --> R["Khoảng lắng: xem lại nhiệm vụ"]
    R --> B["Kết hợp đi đến B và Dùng"]
    R --> L["Nhánh tùy chọn: ban công"]
    L --> B
    B --> G{"Đã xác nhận A và B?"}
    G -->|"Chưa"| H["Giữ nhiệm vụ hiện tại và cho thử lại"]
    H --> B
    G -->|"Rồi"| X["Dùng bàn giao: kết thúc rõ ràng"]
```

Đây là sơ đồ ý định. Phần mã dùng node `exit` có cổng `needFacts`; nó không mô phỏng HUD, hình học hoặc vòng “thử lại” bằng từng lần bấm. Chênh lệch mức trừu tượng phải được nêu rõ để người tích hợp không coi mũi tên là điều kiện vật lý đã được lập trình.

## 5. Giới thiệu–thử áp dụng–kết hợp mà không biến thành bài thi máy móc

### 5.1. Giới thiệu là tạo cơ hội dự đoán

Một đoạn giới thiệu tốt không chỉ đưa chữ lên màn hình. Nó cung cấp:

- Một hành động nhỏ, có mục đích.
- Ít lựa chọn cạnh tranh trong lần đầu.
- Kết quả tương ứng dễ nhận ra.
- Cơ hội thử lại với chi phí thấp.
- Cách xem lại thông tin khi cần.

Ở bảng mô phỏng `use-intro`, robot đứng trong khoảng tương tác, bảng có chữ “Dùng để thử van nước”, và kết quả là một vòi giả đổi trạng thái cùng chữ xác nhận. Sau đó người chơi có thể bước ra ngoài tầm để thấy cùng yêu cầu không còn khả dụng. Không cần gây thất bại bắt buộc; phản hồi phải giải thích đủ khi họ tự thử.

Một vệt sáng thoáng qua không có nghĩa người chơi đã nhìn thấy. Một HUD báo “Hướng dẫn đã hiển thị” chỉ ghi việc hệ thống trình bày, không ghi việc tiếp nhận.

### 5.2. Thử áp dụng riêng là giảm trợ giúp, không đổi luật

Ở luống A, giữ nguyên hành động Dùng và ngưỡng tiếp cận, đổi vị trí và đối tượng. Có thể giảm chữ giải thích lặp lại nhưng vẫn giữ nhãn và khả năng mở trợ giúp. Nếu tắt mọi tín hiệu để “kiểm tra xem họ có nhớ không”, bạn có thể đang kiểm tra trí nhớ ký hiệu thay vì thao tác cốt lõi.

Một lượt dùng thành công chưa đủ kết luận kỹ năng đã bền. Có thể ghi:

- Luống A đã xác nhận.
- Thời điểm gợi ý khả dụng.
- Có mở trợ giúp hay không.
- Người chơi mô tả mục tiêu tiếp theo như thế nào, nếu họ tự nguyện chia sẻ.

Không gọi kết quả đó là “đã học 100%”.

### 5.3. Kết hợp phải tạo quyết định mới từ công cụ cũ

Ở luống B, lối đi vòng qua một bồn cây lớn. Người chơi phải xác định vị trí tiếp cận trước khi dùng. Đây là kết hợp di chuyển và tương tác.

Không đồng thời thêm một bình nước có thể cạn, đổi camera sang góc mới và yêu cầu giữ nút. Ba thay đổi đó có thể hay ở màn khác, nhưng phá mục tiêu chẩn đoán của bản này.

Một biến thể tăng chiều sâu mà không tăng số nút là cho hai phía tiếp cận đều hợp lệ, một phía thuận cho quan sát luống và một phía ngắn hơn. Người chơi đưa ra lựa chọn không gian; hệ thống vẫn tôn trọng cùng quy tắc sử dụng.

### 5.4. Không phải màn nào cũng cần mẫu ba nhịp

Mẫu này là công cụ, không phải tiêu chuẩn nghệ thuật:

- Màn khám phá có thể cho quan sát tự do trước khi giải thích.
- Màn nâng cao có thể bắt đầu bằng tình huống kết hợp, nếu tiền đề từ các màn trước được bảo đảm hoặc có cách ôn.
- Trò chơi dựa vào khám phá luật có thể cố ý không nói hết, nhưng phải phân biệt bí ẩn có chủ đích với tín hiệu thiếu hoặc mâu thuẫn.
- Người quay lại sau thời gian dài có thể cần lời nhắc, dù cờ hướng dẫn trong save đã bật.

Điều bất biến là tính trung thực của hợp đồng: trò chơi đòi gì, đã tạo cơ hội chuẩn bị ra sao, và người chơi có cách lấy lại thông tin không.

## 6. Nhịp độ là cấu trúc yêu cầu, không chỉ là tốc độ

### 6.1. Tách ít nhất ba loại tải

Dùng một vector thô do nhóm tự định nghĩa:

- **Vận động:** mức phối hợp đầu vào và chính xác không gian mà đoạn đó đòi.
- **Quyết định:** số lựa chọn có ý nghĩa hoặc quy tắc cần cân nhắc.
- **Thông tin:** lượng tín hiệu mới cần nhận ra cùng lúc.

Mỗi trục nhận giá trị thứ bậc 0–3 trong **nội bộ bản thiết kế**. `3` không phải gấp ba `1` về trải nghiệm; không thể so các nhóm người chỉ bằng tổng điểm này.

| Nhịp | Vận động | Quyết định | Thông tin | Khoảng thời gian dự kiến, giây |
| --- | --- | --- | --- | --- |
| Cửa vào | 0 | 1 | 1 | 8–15 |
| Giới thiệu di chuyển | 1 | 0 | 1 | 10–20 |
| Áp dụng di chuyển | 2 | 1 | 0 | 12–25 |
| Giới thiệu Dùng | 0 | 1 | 1 | 10–20 |
| Tưới A | 1 | 2 | 0 | 15–30 |
| Khoảng lắng | 0 | 0 | 1 | 8–20 |
| Ban công tùy chọn | 0 | 1 | 1 | Thêm 10–25 |
| Kết hợp tại B | 2 | 2 | 1 | 20–40 |
| Bàn giao | 0 | 0 | 1 | 5–10 |

Các con số là ngân sách thiết kế tự đặt để thảo luận, chưa phải thời gian của bất kỳ người thử nào. Tuyến chính cộng được 88–180 giây; đi thêm ban công là 98–205 giây. Cộng các khoảng không tạo khoảng tin cậy thống kê và không bảo đảm lượt chơi thật nằm trong đó.

### 6.2. Khoảng lắng không đồng nghĩa đứng yên

Một đoạn thấp về yêu cầu điều khiển nhưng có sáu bảng giải thích dài vẫn có tải thông tin cao. Một cảnh đẹp với camera tự xoay mạnh cũng không phải khoảng nghỉ cho mọi người.

Trong bản này, khoảng lắng cho người chơi làm việc có ích ở nhịp riêng: xem `1/2`, định vị B, đọc lại mục tiêu. Không có lời thoại hoặc thông báo phụ bắt buộc tranh sự chú ý.

Có thể đặt một quy tắc cảnh báo thô: tổng ba trục từ 5 trở lên là “nhịp cao”, cần xem lại nếu xuất hiện ba lần liên tiếp. Đây chỉ là bộ lọc để hỏi lại thiết kế. Nó không đo căng thẳng hay mệt mỏi sinh lý.

### 6.3. Thời gian thiết kế phải tách khỏi thời gian điều khiển

Một đoạn chạy thuần có thể ước lượng sơ bộ:

\[
t_{\text{di chuyển}} \approx \frac{d}{v}.
\]

Nếu đường dài 12 đơn vị và tốc độ ổn định là 3 đơn vị/giây thì phần chuyển động lý tưởng là 4 giây. Nó chưa gồm tăng tốc, quay, tìm đường, đọc biển, phản ứng, tương tác hoặc dừng để xem cảnh.

Đổi tốc độ nhân vật để sửa một đoạn nhàm có thể làm hỏng toàn bộ ngưỡng camera và tương tác. Trước hết hỏi đoạn đó có quyết định hay phản hồi mới không. Rút bớt quãng rỗng thường hợp mục tiêu hơn tăng tốc cả trò chơi.

### 6.4. Nhịp độ thay đổi theo tuyến và theo người

Không có một đường cong duy nhất cho mọi lượt chơi:

- Người khám phá dành thời gian ở ban công.
- Người đã quen đi thẳng qua `rest`.
- Người dùng trợ giúp có thêm đoạn đọc nhưng ít thử sai.
- Người tạm dừng không nên bị coi là mắc kẹt hoặc làm lệch đồng hồ gameplay.
- Một lần lỗi tải tài nguyên không phải nhịp căng thẳng có chủ ý.

Vì vậy, lưu cả tuyến đã đi và điều kiện của lượt quan sát. Thời gian hoàn thành chỉ là một tín hiệu; thời gian dài hơn có thể là tò mò, ngập ngừng, gián đoạn hoặc khó điều khiển.

## 7. Dựng không gian để phục vụ kỹ năng

### 7.1. Khóa một hợp đồng điều khiển trước khi đo phòng

Giả sử nguyên mẫu dùng camera từ trên xuống, robot tròn bán kính 0,3 đơn vị thế giới, tốc độ tối đa 3 đơn vị/giây và tầm Dùng 1,2 đơn vị từ tâm robot đến điểm neo tương tác. Đây là dữ kiện bài tập, không phải thông số chung cho mọi game.

Từ đó người dựng cần kiểm tra:

- Khoảng trống dựa trên hình va chạm, không chỉ hình vẽ.
- Điểm neo dùng không nằm sau vật cản ngoài khả năng tiếp cận.
- Tầm Dùng và quy tắc chọn đối tượng giống nhau ở A và B.
- Camera nhìn thấy tín hiệu trước khi người chơi phải quyết định, trong các tỷ lệ khung hình hỗ trợ.
- Lối đi rộng trong vùng giới thiệu trước khi thu hẹp hoặc thêm lựa chọn.
- Hai đối tượng gần nhau có cách phân giải ổn định, không làm gợi ý nhảy liên tục.

Nếu một hành lang rộng 1 đơn vị còn robot có đường kính 0,6, phần dư hình học tổng cộng chỉ 0,4 đơn vị trước khi tính sai số hoặc vật trang trí. Đó không tự động là lối đi phù hợp người mới. Cần chạy motor thật, các thiết bị đầu vào và quan sát người chơi.

### 7.2. Mốc nhìn thấy phải có vai trò, không chỉ đẹp

Đặt bàn giao nhìn thấy từ đầu có thể tạo mục tiêu dài hạn. Đường đi đến A tạo mục tiêu ngắn hạn. Mốc nhà kính giúp người chơi định hướng sau khi nhìn sang nhánh phụ.

Tuy nhiên:

- Vật thể nổi bật nhất nên không mâu thuẫn với việc cần làm.
- Không dùng chỉ màu để phân biệt A và B; có nhãn/hình dáng hoặc dấu hiệu khác.
- Thấy mục tiêu không có nghĩa biết cách tới.
- Một tường kính nhìn xuyên được vẫn có thể cản đường; hình ảnh và va chạm cần giao tiếp quy tắc đó.
- Mốc nhìn thấy ở màn rộng có thể bị HUD che ở màn hẹp.

Cần kiểm tra camera thực, không chỉ sơ đồ từ trên xuống. Sơ đồ có thể làm hai nơi trông rất gần dù camera cho cảm giác hoàn toàn tách biệt.

### 7.3. Blockout phải có hành động thật đủ sớm

Bản khối thô cần motor và quy tắc tương tác đại diện, không nhất thiết có mỹ thuật cuối. Nếu chỉ bay camera tự do qua các phòng, bạn chưa kiểm tra chuỗi hành động của người chơi.

Epic trình bày blockout như một cách thử bố cục và hành động trước khi hoàn thiện hình ảnh, đồng thời dùng sơ đồ node để suy nghĩ về chuỗi hoạt động và nhánh. Trong bài này, ta dùng cùng tinh thần thử sớm nhưng tự xây nhà kính, không sao chép màn mẫu. [Epic: Project Setup and Level Blockout](https://dev.epicgames.com/documentation/en-us/unreal-engine/designer-01-project-setup-and-level-blockout-in-unreal-engine).

Bạn có thể dựng khối bằng công cụ đang dùng. Tài liệu Godot mô tả CSG như công cụ nguyên mẫu và lưu ý giới hạn khi hình học phức tạp. Không cần biến bài thiết kế nhịp thành bài tối ưu CSG; chỉ dùng khối đơn giản đủ xác minh khoảng trống, hướng nhìn và vị trí tương tác. [Godot 4.5: Prototyping levels with CSG](https://docs.godotengine.org/en/4.5/tutorials/3d/csg_tools.html).

## 8. Kiểm tra trừu tượng: điều gì có thể tự động phát hiện?

### 8.1. Một đồ thị phòng là chưa đủ

Nếu chỉ hỏi “có đường từ cửa vào tới cửa ra không?”, bạn có thể bỏ sót:

- Đường đến kiểm tra Dùng nhưng chưa đi qua phần giới thiệu.
- Cửa ra nối được về hình học nhưng thiếu cờ tưới A.
- Một nhánh một chiều có thể vào nhưng không bao giờ quay lại tuyến có thể hoàn thành.
- Một phần bắt buộc không thể tới.
- Đoạn mang nhãn “nghỉ” nhưng vector yêu cầu vẫn cao.

Ta dùng trạng thái mở rộng:

\[
S = (\text{nhịp vừa hoàn thành},\ \text{các kỹ năng đã được giới thiệu},\
\text{các sự thật tiến trình}).
\]

Với 9 node, 2 bit giới thiệu và 2 bit tiến trình, số tổ hợp thô tối đa là \(9 \times 2^4 = 144\). Không phải cả 144 trạng thái đều có thể tới; bản cơ sở chỉ có 9.

### 8.2. Hai loại điều kiện có ý nghĩa khác nhau

`needSkills` chỉ dùng để **cảnh báo thứ tự giới thiệu**. Nếu `move-check` xuất hiện trước `move-intro`, bộ kiểm tra vẫn duyệt đường đó và báo. Nó không dựng tường vô hình để chặn người chơi chưa đọc hướng dẫn.

`needFacts` là **cổng gameplay trong mô hình**. `exit` chỉ hợp lệ khi có cả `bedA` và `bedB`. Nếu thiếu một cờ, cạnh đi vào cổng không tạo trạng thái mới.

`grant` giả định nhịp đã được hoàn thành và kết quả tương ứng đã được xác nhận. Chương trình không tạo sự kiện tưới chỉ vì robot bước vào một vùng. Khi tích hợp engine, bạn phải giữ đúng ranh giới này.

Cũng vậy, `introduce` nghĩa là cơ hội giới thiệu đã được đi qua theo mô hình, không phải người chơi hiểu hoặc nhớ.

### 8.3. Kiểm tra từ mọi trạng thái có thể tới

Bộ phân tích duyệt xuôi để tìm các trạng thái có thể đạt, sau đó duyệt ngược từ các đích hợp lệ.

- Có ít nhất một đích: tồn tại một đường hoàn thành trong mô hình.
- Mọi trạng thái có thể tới đều có đường tới đích: không có bế tắc theo những biến và cạnh đã mô hình hóa.
- Một trạng thái không thể quay tới đích được báo trong `strandedStates`.

Hai điều đầu không giống nhau. Một màn có đường thắng vẫn có thể chứa nhánh làm người chơi mắc kẹt.

Đồ thị có chu trình vẫn phân tích được vì các bit chỉ được thêm, không bị xóa và không gian trạng thái hữu hạn. Nếu trò chơi cho tiêu chìa khóa, mở rồi đóng cửa, hoặc mất tài nguyên, bạn phải thêm chúng vào trạng thái và xét lại giới hạn. Không thể dùng bộ kiểm tra này để khẳng định an toàn cho mọi hệ thống vật phẩm.

## 9. Ví dụ hoàn chỉnh: phân tích kế hoạch nhà kính

**Đầu vào của case.** Bản tóm tắt ở mục 4 được mã hóa thành đúng 9 nhịp, hai kỹ năng `move/use`, hai cờ `bedA/bedB`, tuyến chính cùng nhánh ban công; mọi số giây vẫn là ước lượng thiết kế. Dữ liệu `plan` ngay trong chương trình là toàn bộ đầu vào, không phụ thuộc một bài khác.

**Sản phẩm đầu ra.** Một file JavaScript tự chạy cùng báo cáo `audit`, ngân sách hai tuyến và 43 kiểm tra mẫu. Bản cơ sở được chấp nhận về logic khi có 1 trạng thái đích, 9 trạng thái có thể tới, không có cảnh báo giới thiệu, không có node không thể tới và không có trạng thái mắc kẹt; tuyến chính có ngân sách 88–180 giây, tuyến ban công 98–205 giây. Đây là nghiệm thu mô hình, chưa phải nghiệm thu motor, camera hoặc chất lượng trải nghiệm.

**Vì sao dùng thiết kế này?**

- Tách bit giới thiệu khỏi cờ tiến trình để không biến việc trình bày hướng dẫn thành bằng chứng thành thạo, hoặc thành một khóa vô hình của gameplay.
- Duyệt ngược từ đích sau khi duyệt xuôi để phát hiện cả trạng thái không còn đường hoàn thành, thay vì chỉ chứng minh tồn tại một tuyến thắng.
- Đặt ban công ngoài các phụ thuộc bắt buộc để người bỏ nhánh không bị thiếu cơ hội chuẩn bị; bộ thử chuyển hướng dẫn lên ban công cho thấy lỗi này cụ thể.
- Giữ ngân sách thời gian và ba trục tải như giả thuyết thiết kế có tên, không đưa chúng vào điều kiện thắng hoặc diễn giải như số đo con người.
- Có dữ liệu lỗi chủ động và kiểm thử thứ tự node để phân biệt kết quả đúng theo luật với kết quả tình cờ đúng ở một đường đi hoặc thứ tự lưu trữ.

**Nhánh ngoại lệ phải đọc cùng kết quả chuẩn.** Mục 9.2 thử đường tắt bỏ phần giới thiệu, bỏ cờ A và nhánh không thể thoát; mục 9.3 ghi rõ các yếu tố bị loại khỏi mô hình. Khi báo cáo còn cảnh báo hoặc `strandedStates`, sửa thiết kế hoặc mô hình và chạy lại, không tự đổi nhãn để giấu lỗi.

Lưu khối JavaScript sau thành `level-beats.cjs` rồi chạy `node level-beats.cjs` trên Node.js hiện đại có module tích hợp `node:assert/strict`. Không cài package, không truy cập mạng, không đọc tài nguyên game. Chương trình chỉ kiểm tra dữ liệu ví dụ nằm trong chính nó.

Các mảng `load` lần lượt là vận động, quyết định và thông tin. Khoảng `seconds` là ngân sách ước lượng, không phải số đo. `shortestRoute` tối thiểu theo số cạnh nhịp; nó không tối ưu thời gian, khoảng cách hay cảm giác chơi.

```javascript
"use strict";
const assert = require("node:assert/strict");

const SKILLS = ["move", "use"];
const FACTS = ["bedA", "bedB"];
const KINDS = new Set(["orient", "teach", "check", "rest", "optional", "combine", "goal"]);
const own = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
function insist(ok, message) { if (!ok) throw new Error(message); }
function exactKeys(o, required) {
  insist(o && typeof o === "object" && !Array.isArray(o), "record required");
  insist(Object.keys(o).length === required.length &&
    required.every(k => own(o, k)), "unexpected or missing field");
}
function bits(names, dictionary) {
  insist(Array.isArray(names), "name list required");
  let out = 0;
  for (const name of names) {
    const i = dictionary.indexOf(name);
    insist(i >= 0 && !(out & (1 << i)), "unknown or duplicate name");
    out |= 1 << i;
  }
  return out;
}
function bitNames(mask, dictionary) {
  return dictionary.filter((_, i) => mask & (1 << i));
}
function compile(plan) {
  exactKeys(plan, ["start", "nodes"]);
  insist(typeof plan.start === "string", "start required");
  insist(Array.isArray(plan.nodes) && plan.nodes.length > 0 &&
    plan.nodes.length <= 50, "use 1..50 nodes");
  const map = new Map();
  for (const n of plan.nodes) {
    exactKeys(n, ["id", "kind", "introduce", "needSkills",
      "grant", "needFacts", "load", "seconds", "next"]);
    insist(typeof n.id === "string" && /^[a-z][a-z0-9-]{0,39}$/.test(n.id),
      "bad node id");
    insist(!map.has(n.id), "duplicate node");
    insist(KINDS.has(n.kind), "bad kind");
    insist(Array.isArray(n.load) && n.load.length === 3 &&
      n.load.every(v => Number.isInteger(v) && v >= 0 && v <= 3),
      "load must have three integer design ratings 0..3");
    insist(Array.isArray(n.seconds) && n.seconds.length === 2 &&
      n.seconds.every(v => Number.isFinite(v) && v >= 0) &&
      n.seconds[0] <= n.seconds[1], "bad duration interval");
    insist(Array.isArray(n.next) && n.next.every(x => typeof x === "string") &&
      new Set(n.next).size === n.next.length, "bad edge list");
    const teach = bits(n.introduce, SKILLS);
    const use = bits(n.needSkills, SKILLS);
    const give = bits(n.grant, FACTS);
    const gate = bits(n.needFacts, FACTS);
    insist(!teach || n.kind === "teach", "only teach nodes introduce skills");
    insist(n.kind !== "goal" || n.next.length === 0, "goal must be terminal");
    map.set(n.id, {
      id: n.id, kind: n.kind, teach, use, give, gate,
      load: n.load.slice(), seconds: n.seconds.slice(), next: n.next.slice()
    });
  }
  insist(map.has(plan.start), "unknown start");
  insist([...map.values()].some(n => n.kind === "goal"), "goal required");
  for (const n of map.values()) {
    for (const id of n.next) insist(map.has(id), "edge to unknown node");
  }
  return { start: plan.start, map };
}

// State means "this beat has completed", not "player has mastered the skill".
function enter(n, introduced, facts) {
  if ((facts & n.gate) !== n.gate) return null;
  const missing = n.use & ~introduced;
  return {
    state: { node: n.id, introduced: introduced | n.teach, facts: facts | n.give },
    missing
  };
}
const key = s => s.node + "|" + s.introduced + "|" + s.facts;

function analyze(plan) {
  const c = compile(plan);
  const first = enter(c.map.get(c.start), 0, 0);
  insist(first !== null, "start is gated");
  const queue = [first.state], states = new Map([[key(first.state), first.state]]);
  const reverse = new Map([[key(first.state), new Set()]]);
  const parent = new Map([[key(first.state), null]]);
  const issues = new Map();
  function note(n, missing) {
    for (const skill of bitNames(missing, SKILLS)) {
      issues.set(n + ":" + skill, { beat: n, skill });
    }
  }
  note(c.start, first.missing);
  const wins = [];
  for (let at = 0; at < queue.length; at++) {
    const s = queue[at], sk = key(s), n = c.map.get(s.node);
    if (n.kind === "goal") wins.push(sk);
    for (const id of n.next) {
      const result = enter(c.map.get(id), s.introduced, s.facts);
      if (result === null) continue;
      note(id, result.missing);
      const tk = key(result.state);
      if (!states.has(tk)) {
        states.set(tk, result.state);
        reverse.set(tk, new Set());
        parent.set(tk, sk);
        queue.push(result.state);
      }
      reverse.get(tk).add(sk);
    }
  }
  // Reverse reachability: can each reachable state still finish?
  const canWin = new Set(wins), backwards = wins.slice();
  for (let at = 0; at < backwards.length; at++) {
    for (const prev of reverse.get(backwards[at])) {
      if (!canWin.has(prev)) { canWin.add(prev); backwards.push(prev); }
    }
  }
  let shortestRoute = null;
  if (wins.length) {
    const path = [];
    for (let k = wins[0]; k !== null; k = parent.get(k)) path.push(states.get(k).node);
    shortestRoute = path.reverse();
  }
  const reachableNodes = new Set(queue.map(s => s.node));
  const stranded = [...states.keys()].filter(k => !canWin.has(k)).sort();
  return {
    reachableStates: states.size,
    goalStates: wins.length,
    unintroduced: [...issues.values()].sort((a, b) =>
      (a.beat + ":" + a.skill).localeCompare(b.beat + ":" + b.skill, "en")),
    unreachableNodes: [...c.map.keys()].filter(id => !reachableNodes.has(id)).sort(),
    strandedStates: stranded,
    shortestRoute
  };
}

function routeBudget(plan, route) {
  const c = compile(plan);
  insist(Array.isArray(route) && route.length > 0 && route.length <= 500,
    "route must have 1..500 steps");
  insist(route[0] === c.start, "route must begin at start");
  let introduced = 0, facts = 0, minSeconds = 0, maxSeconds = 0;
  let highRun = 0, longestHighRun = 0, previous = null;
  const missing = [];
  for (const id of route) {
    const n = c.map.get(id);
    insist(n, "unknown route node");
    if (previous !== null) insist(c.map.get(previous).next.includes(id), "not an edge");
    const r = enter(n, introduced, facts);
    insist(r !== null, "route crosses a closed gate");
    if (r.missing) missing.push({ beat: id, skills: bitNames(r.missing, SKILLS) });
    ({ introduced, facts } = r.state);
    minSeconds += n.seconds[0]; maxSeconds += n.seconds[1];
    const high = n.load.reduce((a, b) => a + b, 0) >= 5;
    highRun = high ? highRun + 1 : 0;
    longestHighRun = Math.max(longestHighRun, highRun);
    previous = id;
  }
  return { minSeconds, maxSeconds, longestHighRun,
    finished: c.map.get(previous).kind === "goal",
    facts: bitNames(facts, FACTS), missing };
}
const node = (id, kind, introduce, needSkills, grant, needFacts, load, seconds, next) =>
  ({ id, kind, introduce, needSkills, grant, needFacts, load, seconds, next });

const plan = { start: "entry", nodes: [
  node("entry", "orient", [], [], [], [], [0,1,1], [8,15], ["move-intro"]),
  node("move-intro", "teach", ["move"], [], [], [], [1,0,1], [10,20], ["move-check"]),
  node("move-check", "check", [], ["move"], [], [], [2,1,0], [12,25], ["use-intro"]),
  node("use-intro", "teach", ["use"], [], [], [], [0,1,1], [10,20], ["use-check"]),
  node("use-check", "check", [], ["use"], ["bedA"], [], [1,2,0], [15,30], ["rest"]),
  node("rest", "rest", [], [], [], [], [0,0,1], [8,20], ["combine","lookout"]),
  node("lookout", "optional", [], [], [], [], [0,1,1], [10,25], ["combine"]),
  node("combine", "combine", [], ["move","use"], ["bedB"], [],
    [2,2,1], [20,40], ["exit"]),
  node("exit", "goal", [], [], [], ["bedA","bedB"], [0,0,1], [5,10], [])
]};
const copy = value => JSON.parse(JSON.stringify(value));
const atNode = (p, id) => p.nodes.find(n => n.id === id);
const audit = analyze(plan);
const main = audit.shortestRoute;
const side = main.slice(0, 6).concat("lookout", main.slice(6));
const mainBudget = routeBudget(plan, main), sideBudget = routeBudget(plan, side);

let checks = 0;
function eq(actual, expected) { checks++; assert.deepEqual(actual, expected); }
function rejects(fn) { checks++; assert.throws(fn); }
eq(audit.reachableStates, 9);
eq(audit.goalStates, 1);
eq(audit.unintroduced, []);
eq(audit.strandedStates, []);
eq(audit.unreachableNodes, []);
eq(main, ["entry","move-intro","move-check","use-intro","use-check","rest","combine","exit"]);
eq(mainBudget, { minSeconds:88, maxSeconds:180, longestHighRun:1,
  finished:true, facts:["bedA","bedB"], missing:[] });
eq(sideBudget.minSeconds, 98); eq(sideBudget.maxSeconds, 205);
eq(sideBudget.longestHighRun, 1);

const shortcut = copy(plan);
atNode(shortcut, "entry").next.push("move-check");
eq(analyze(shortcut).unintroduced, [{ beat:"combine", skill:"move" },
  { beat:"move-check", skill:"move" }]);
const optionalTeaching = copy(plan);
atNode(optionalTeaching, "use-intro").introduce = [];
atNode(optionalTeaching, "lookout").kind = "teach";
atNode(optionalTeaching, "lookout").introduce = ["use"];
eq(analyze(optionalTeaching).unintroduced, [{beat:"combine",skill:"use"},
  {beat:"use-check",skill:"use"}]);
const trapped = copy(plan);
trapped.nodes.push(node("deadend", "optional", [], [], [], [], [0,0,0], [1,2], []));
atNode(trapped, "rest").next.push("deadend");
eq(analyze(trapped).goalStates, 1);
eq(analyze(trapped).strandedStates, ["deadend|3|1"]);
const missedFact = copy(plan);
atNode(missedFact, "use-intro").next.push("rest");
eq(analyze(missedFact).goalStates, 1);
eq(analyze(missedFact).strandedStates.length, 3);
const recovered = copy(missedFact);
atNode(recovered, "combine").next.push("use-check");
eq(analyze(recovered).strandedStates, []);
const noRest = copy(plan);
atNode(noRest, "use-check").load = [2,2,1];
atNode(noRest, "rest").load = [2,2,1];
eq(routeBudget(noRest, main).longestHighRun, 3);
eq(routeBudget(plan, main.slice(0,3)).finished, false);
rejects(() => routeBudget(plan, ["entry", "exit"]));
rejects(() => routeBudget(missedFact,
  ["entry","move-intro","move-check","use-intro","rest","combine","exit"]));

for (const mutate of [
  p => atNode(p,"rest").next.push("missing"),
  p => p.nodes.push(copy(p.nodes[0])),
  p => atNode(p,"entry").seconds = [4,3],
  p => atNode(p,"entry").seconds = [0,Infinity],
  p => atNode(p,"entry").load = [0,0,-1],
  p => atNode(p,"entry").introduce = ["move"],
  p => atNode(p,"move-intro").introduce = ["move","move"],
  p => atNode(p,"combine").needSkills = ["teleport"],
  p => atNode(p,"exit").needFacts = ["not-defined"],
  p => atNode(p,"exit").next = ["rest"],
  p => p.start = "missing",
  p => atNode(p,"entry").typo = true
]) {
  const bad = copy(plan); mutate(bad); rejects(() => analyze(bad));
}
for (let i = 0; i < plan.nodes.length; i++) {
  const p = copy(plan);
  p.nodes = p.nodes.slice(i).concat(p.nodes.slice(0,i));
  eq(analyze(p), audit);
}
eq(plan.nodes.length, 9);
console.log(JSON.stringify({ audit, mainBudget, sideBudget, checks }, null, 2));
```


### 9.1. Kết quả chuẩn để đối chiếu

Chương trình in một đối tượng có ba phần chính và `checks: 43`. Với bản cơ sở:

```text
reachableStates = 9
goalStates = 1
unintroduced = []
unreachableNodes = []
strandedStates = []

Tuyến chính:
entry → move-intro → move-check → use-intro → use-check → rest → combine → exit
Ngân sách: 88–180 giây; chuỗi nhịp cao dài nhất: 1

Tuyến qua ban công:
entry → move-intro → move-check → use-intro → use-check → rest → lookout → combine → exit
Ngân sách: 98–205 giây; chuỗi nhịp cao dài nhất: 1
```

Các trường `facts` ở hai tuyến đều là `["bedA", "bedB"]`, `finished` là `true`, và `missing` là mảng rỗng. Một tuyến dừng sau `move-check` có thể hợp lệ như phần đường đã đi nhưng `finished` phải là `false`.

`checks` chỉ đếm những lời gọi kiểm thử trong ví dụ. Nó không đếm trạng thái người thật, không đo độ khó và không phải chứng chỉ chất lượng màn.

### 9.2. Đọc những bản sửa cố ý sai

**Thêm cạnh `entry → move-check`.** Bản đồ có đường ngắn hơn nhưng không bảo đảm giới thiệu di chuyển. Báo cáo tìm thấy `move-check:move` và `combine:move`. Kỹ năng `move` vẫn thiếu ở phần kết hợp trên tuyến đi tắt. Không nên xóa cảnh báo chỉ vì người dựng tự biết đi.

**Chuyển giới thiệu `use` lên ban công.** Người đi qua ban công có chuẩn bị, nhưng người chọn đường chính thì không. Báo cáo tìm thấy `use-check:use` và `combine:use`. Thực tế cờ A/B vẫn có thể được cấp trong mô hình, vì cờ giới thiệu không phải khóa gameplay. Điều này minh họa vì sao “có đường thắng” không đồng nghĩa chuỗi hướng dẫn hợp lý.

**Thêm một ngõ cụt có thể vào từ `rest`.** Vẫn tồn tại một đích thắng, nhưng trạng thái `deadend|3|1` không thể thoát. Số `3` là hai bit giới thiệu cùng bật; số `1` là chỉ có `bedA`. Chương trình không tự xem “tải lại màn” là một đường hồi phục: nếu thiết kế hứa có hồi phục, phải mô hình hóa hoặc kiểm tra đường đó riêng.

**Đi từ `use-intro` thẳng tới `rest`.** Tuyến cũ vẫn hoàn thành được. Tuyến tắt bỏ qua A tạo ba trạng thái mắc kẹt: ở khoảng lắng chưa có A, ở ban công chưa có A, và sau B chỉ có B. Liên kết `combine → exit` tồn tại trên giấy, nhưng cổng cuối từ chối.

**Cho `combine` quay về `use-check`.** Nhánh thiếu A có thể bổ sung A rồi quay tới B và hoàn thành. `strandedStates` trở lại rỗng. Đây là một cách sửa về logic, chưa chắc là cách sửa tốt về không gian hoặc nhịp. Có thể tốt hơn nếu không cho bỏ qua phần tưới A ngay từ đầu.

**Đổi nhãn tải mà không đổi hình học.** Khi `use-check` và `rest` đều đổi thành `[2,2,1]`, cùng với `combine` vốn đã cao, tuyến chính có chuỗi ba nhịp cao. Bộ kiểm tra không biết vì sao. Người thiết kế phải xem có thêm chữ, thao tác, lựa chọn hoặc hiệu ứng nào gây tăng yêu cầu; không giải quyết bằng việc chỉ hạ điểm trong bảng.

### 9.3. Giới hạn cố ý của chương trình

Bộ kiểm tra này không mô phỏng:

- Nhân vật thật đi lọt lối đi, trượt theo tường hoặc chọn điểm neo.
- Luống thực sự nhìn thấy trên camera, ánh sáng, màu và kích thước chữ.
- Sự khác nhau về tốc độ đọc hoặc thao tác giữa các người chơi.
- Một lần gợi ý đã hiện nhưng người chơi không nhận ra.
- Thời gian bị tạm dừng, mất tiêu điểm hoặc tải tài nguyên.
- Vật phẩm tiêu hao, cửa đóng lại hoặc các cờ có thể bị xóa.
- Tương tác mạng, lưu game hoặc phục hồi sau sự cố.
- Việc đặt nhãn `rest` có thật sự tạo khoảng lắng.
- Tính hấp dẫn, tò mò, tự tin hoặc mức hài lòng.

Mỗi node có thời gian và cờ được cấp khi hoàn thành nhịp. Nếu một node có thể làm nửa chừng rồi rời đi, hãy chia nhỏ node hoặc thêm trạng thái phù hợp trước khi dùng kết quả để kết luận tiến trình.

Không nhập dữ liệu bản đồ hàng nghìn cơ chế vào mô hình bit nhỏ này rồi xem kết quả là kiểm chứng toàn game. Tập kỹ năng và tập cờ ở đây cố định ở hai phần tử mỗi tập. Muốn mở rộng, đổi cả từ điển, kiểm thử, mô tả ngữ nghĩa và giới hạn tài nguyên; phép toán bit của JavaScript không phải biểu diễn không giới hạn.

## 10. Chuyển kế hoạch thành blockout và bằng chứng thực tế

### 10.1. Đừng làm đẹp trước khi kiểm tra hợp đồng

Một thứ tự triển khai có ích:

1. Chốt bản tóm tắt, hành động bắt buộc, trạng thái khởi đầu và điều kiện bàn giao.
2. Vẽ sơ đồ nhịp và đánh dấu nhánh tùy chọn.
3. Chạy bộ kiểm tra trừu tượng, ghi lại những gì chưa có trong mô hình.
4. Dựng khối thô với kích thước tương đối và mốc nhìn.
5. Gắn motor, camera, tương tác và HUD đủ đại diện.
6. Chạy từ điểm bắt đầu thật, không dùng camera bay hoặc console cho đường kiểm thử chính.
7. Thử các tuyến đi thẳng, khám phá, quay lại và cố dùng bàn giao sớm.
8. Mới tổ chức quan sát người chơi tự nguyện với nhiệm vụ và bản dựng được ghi rõ.
9. Sửa một giả thuyết chính mỗi lần, rồi kiểm tra hồi quy các điều kiện đã chốt.

Không cấm sửa nhiều lỗi rõ ràng trong một lần dựng. Nhưng nếu đổi camera, độ rộng lối, cách chọn vật thể và toàn bộ gợi ý cùng lúc, một kết quả tốt hơn không chỉ ra yếu tố nào có tác dụng.

### 10.2. Điều kiện thắng là việc của logic tiến trình

Trong engine, luống A phải phát kết quả đã chấp nhận tới nguồn trạng thái. Nguồn đó ghi A xong một cách lặp an toàn. HUD hiển thị phép chiếu từ tập luống đã hoàn thành, không tự cộng khi thấy hoạt ảnh.

Một lần nhấn bàn giao cần:

- Chụp hoặc đọc trạng thái hiện tại theo hợp đồng cập nhật của game.
- Kiểm tra đủ A/B và màn chưa hoàn thành.
- Xác nhận bàn giao đúng đối tượng, đúng ngữ cảnh.
- Chuyển sang trạng thái hoàn thành đúng một lần.
- Cung cấp phản hồi rõ ràng và đường tiếp tục hoặc chơi lại.

Nếu người chơi bàn giao khi mới `1/2`, trò chơi nói còn luống nào, giữ tiến trình đúng và cho quay lại. Không phát hoạt ảnh “thắng” trước rồi mới phát hiện thiếu cờ.

Epic có tài liệu riêng về đóng vòng chơi bằng điều kiện thắng và chuyển màn. Hệ quả sử dụng ở đây là tách cổng kết thúc khỏi việc chỉ chạm một vùng không gian; không phải mọi ví dụ cơ chế trong tài liệu đó đều thuộc phạm vi nhà kính. [Epic: Complete the Level](https://dev.epicgames.com/documentation/en-us/unreal-engine/designer-10-complete-the-level-in-unreal-engine).

### 10.3. Ghi dấu vết đủ để kiểm tra giả thuyết

Một dấu vết tối thiểu có thể lưu các mục sau trong bộ đệm của nguyên mẫu:

| Trường | Ý nghĩa | Không nên suy ra |
| --- | --- | --- |
| Phiên bản màn và cấu hình | Bản dựng nào, các hỗ trợ nào đang bật | Mọi lượt đều có cùng điều kiện |
| Node/nhịp hiện tại | Vùng trải nghiệm theo quy tắc do nhóm định nghĩa | Người chơi đã đọc hết thông tin ở đó |
| Thời điểm gợi ý thực sự sẵn sàng | Adapter UI xác nhận có thể hiển thị tương tác | Người chơi đã nhìn hoặc hiểu gợi ý |
| Hành động yêu cầu và kết quả | Dùng bị từ chối vì ngoài tầm, hoặc tưới đã xác nhận | Người chơi bấm sai vì không có kỹ năng |
| Mục tiêu mở lại | Người chơi có yêu cầu xem nhiệm vụ | Việc dùng trợ giúp là thất bại |
| Tạm dừng/mất tiêu điểm | Khoảng thời gian không nên gộp vào tác vụ như cũ | Người chơi đang do dự |
| Hoàn thành hoặc dừng lượt | Kết quả có lý do và mốc thời gian | Lượt dừng tương đương hoàn thành chậm |

Thời gian đo phải có hợp đồng: đồng hồ nào, có tăng khi pause không, mốc bắt đầu là tải xong hay người chơi nhận điều khiển, và mốc kết thúc có phải kết quả xác nhận không. Không lấy thời gian mạng, thời gian video và thời gian mô phỏng trộn vào một phép trừ.

Không cần thu tên thật hoặc thông tin nhạy cảm để hỏi “đoạn B có dễ tìm hơn không?”. Xin phép trước khi ghi âm/hình, nói rõ họ có thể dừng và chỉ lưu những dữ liệu cần cho mục tiêu thử nghiệm.

### 10.4. Mẫu một lượt quan sát không dẫn dắt

Nhiệm vụ trung lập:

> “Hãy hoàn thành việc chăm hai luống rồi bàn giao. Bạn có thể dùng các tùy chọn và trợ giúp trong trò chơi. Có thể dừng bất cứ lúc nào.”

Không nói “đi sang trái rồi nhấn nút ở luống”. Câu đó giúp lượt chạy xong nhưng phá khả năng quan sát định hướng.

Người quan sát ghi lại vị trí và trạng thái khi người chơi ngập ngừng; đừng đoán lý do ngay. Sau tác vụ, có thể hỏi:

- “Ở đây bạn nghĩ trò chơi muốn bạn làm gì?”
- “Bạn nhận ra luống A đã xong bằng dấu hiệu nào?”
- “Khi nhìn thấy bàn giao, bạn nghĩ còn thiếu điều gì?”
- “Có chỗ nào khiến bạn muốn dừng hoặc cần một cách điều khiển khác không?”

Không biến buổi thử thành bài kiểm tra cá nhân. Sai sót là dữ liệu về sự kết hợp giữa thiết kế, triển khai, điều kiện sử dụng và nhu cầu người chơi.

### 10.5. Giữ mục tiêu có thể xem lại

Một mục tiêu biến mất sau vài giây khiến màn phụ thuộc vào trí nhớ của lời nhắc, không chỉ kỹ năng đang dạy. Giữ sổ nhiệm vụ hoặc mục tiêu hiện tại với A/B đã hoàn thành rõ ràng, và tách nhiệm vụ chính khỏi ban công tùy chọn.

Xbox XAG 109 đề cập khả năng xem lại nhiệm vụ, tiến trình và hướng dẫn. Áp dụng vào màn này là cung cấp thông tin hiện tại và trợ giúp theo yêu cầu, không coi một bảng nút bấm tĩnh là bằng chứng đã dạy xong cơ chế. [Xbox XAG 109: Objective clarity](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-109-objective-clarity).

### 10.6. Khi dữ liệu trái ý định thiết kế

Ví dụ, nhiều lượt dừng ở khoảng lắng:

- Nếu người chơi đang ngắm cảnh và sau đó tự đi tiếp, đó có thể phù hợp mục tiêu khám phá.
- Nếu họ không nhận ra B còn chưa tưới, cần sửa tiến trình và mục tiêu hiển thị.
- Nếu họ biết B nhưng không tìm được lối, cần sửa dẫn hướng hoặc bố cục.
- Nếu họ tới B mà gợi ý chập chờn, cần sửa chọn mục tiêu và ngưỡng tương tác.
- Nếu họ biết làm nhưng thao tác vật lý gây khó, cần xem phương án điều khiển hoặc thông số hỗ trợ.

Không dùng một mũi tên HUD để “sửa nhịp” cho mọi nguyên nhân. Thêm trợ giúp sai chỗ có thể che lỗi logic và tạo thêm nhiễu.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có thể kiểm tra | Cách sửa hoặc thử lại |
| --- | --- | --- |
| Có nhiều phòng nhưng người chơi nói mọi thứ giống nhau | Đếm không gian thay vì quyết định, phản hồi hoặc quy tắc | Gắn câu hỏi thiết kế cho từng nhịp; gộp hoặc bỏ phần không có vai trò |
| Màn “dễ” nhưng người mới không biết làm gì | Mục tiêu cảm tính, không có trạng thái và tín hiệu rõ | Viết hành vi cụ thể, thể hiện A/B và việc bàn giao; thử nhiệm vụ không dẫn dắt |
| Người bỏ ban công không biết Dùng | Kiến thức bắt buộc chỉ có ở nhánh tùy chọn | Đưa phần giới thiệu lên tuyến bắt buộc hoặc thiết kế nhiều tuyến tự đủ chuẩn bị |
| Bộ kiểm tra báo có đường thắng nhưng có người bị kẹt | Chỉ kiểm tra tồn tại đích, không xét mọi trạng thái có thể tới | Duyệt ngược từ đích; mô hình hóa cờ và các cạnh hồi phục thật |
| Ra cửa cuối sớm mà không biết thiếu gì | Cổng chỉ từ chối, không diễn đạt điều kiện còn thiếu | Giữ mục tiêu xem lại được; hiển thị luống còn thiếu, không xóa phần đã xong |
| Đoạn mang nhãn nghỉ vẫn quá tải | Nhiều chữ, hiệu ứng hoặc quyết định mới cùng xuất hiện | Tách tải thông tin/điều khiển; bỏ thông báo phụ và cho người chơi tự tiến |
| Thời gian ước lượng tốt nhưng thực tế chậm | Dùng khoảng cách chia tốc độ như toàn bộ trải nghiệm | Ghi riêng đọc, định hướng, thử lại, pause; kiểm tra motor và người thử thật |
| Phần kết hợp gây khó nhưng không biết vì sao | Thêm nhiều cơ chế và đổi luật phản hồi cùng lúc | Chỉ thay một chiều chính; giữ nguyên ngữ pháp đã giới thiệu |
| Đi ngang luống cũng được tính hoàn thành | Trigger không gian cấp cờ thay cho kết quả tương tác | Chỉ cấp cờ khi nguồn gameplay xác nhận; thử trường hợp bị từ chối hoặc lặp sự kiện |
| Người dùng hỗ trợ bị ghi là “không hiểu” | Trộn định nghĩa thành công với việc không dùng trợ giúp | Báo riêng cấu hình, hành vi và kết quả; hỏi nhu cầu thay vì gán nhãn người chơi |
| Blockout chạy được nhưng bản mỹ thuật bị che gợi ý | Va chạm, camera hoặc hiệu ứng cuối thay đổi hợp đồng | Kiểm tra hồi quy trên bản xuất và các tỷ lệ màn hình, không chỉ bản khối |
| “Ba nhịp cao” luôn được sửa bằng hạ số trong bảng | Nhầm công cụ thảo luận với dữ liệu thực nghiệm | Sửa yêu cầu thực hoặc ghi lý do giữ, rồi quan sát; không chỉnh nhãn để hết cảnh báo |

Những nguyên nhân trong bảng là giả thuyết để kiểm tra, không phải chẩn đoán tự động. Một biểu hiện có thể có nhiều nguyên nhân cùng lúc.

## Bài thực hành

Mỗi bài dùng dữ kiện riêng nêu ngay trong đề; không cộng biến đổi từ bài trước. Khi sửa bản kế hoạch, luôn tạo một bản sao từ `plan` cơ sở.

### Bài 1 — Chuyển ý định thành hợp đồng thiết kế

Đầu vào: một người mô tả màn nhà kính là “dễ, đẹp, dài khoảng ba phút và dạy cách tưới”.

Viết bản tóm tắt không quá 12 dòng, gồm người chơi giả định, điều kiện thắng, hai kỹ năng cốt lõi, một chi phí thử sai, một yếu tố không dạy và hai bằng chứng cần quan sát. Phân biệt rõ ba phút là ước lượng hay thời hạn.

Đầu ra cần đủ để một người dựng blockout quyết định A/B đã xong khi nào; không được dùng từ “hiểu” làm một cờ hệ thống.

### Bài 2 — Tìm hậu quả của một đường tắt

Từ `plan` cơ sở, chỉ thêm cạnh `entry → move-check`.

Trước khi chạy mã, liệt kê những cặp nhịp/kỹ năng sẽ xuất hiện trong `unintroduced`. Giải thích vì sao bản đồ vẫn có thể có đích thắng dù cảnh báo không rỗng. Đề xuất một cách sửa không cần buộc người chơi đứng chờ một đoạn video.

Đầu ra: hai cặp cảnh báo, giải thích và bản sửa sơ đồ.

### Bài 3 — Dạy ở nhánh tùy chọn

Từ `plan` cơ sở:

1. Xóa `["use"]` khỏi `use-intro.introduce`.
2. Đổi `lookout.kind` thành `"teach"`.
3. Đặt `lookout.introduce = ["use"]`.
4. Không sửa cạnh hoặc các trường khác.

Hãy dự đoán cảnh báo. Sau đó trả lời: nếu mọi người trong buổi thử đầu tiên đều tình cờ lên ban công và thắng, có đủ cơ sở bỏ qua lỗi này không? Viết một thay đổi nhỏ giữ ban công là phần tự chọn.

Đầu ra: hai cặp cảnh báo và quyết định thiết kế có lý do.

### Bài 4 — Có đường thắng nhưng vẫn mắc kẹt

Từ `plan` cơ sở, chỉ thêm cạnh `use-intro → rest`. Giữ `exit.needFacts = ["bedA","bedB"]`.

Liệt kê ba trạng thái mắc kẹt theo định dạng `node|introducedMask|factsMask`. Nhắc lại quy ước bit: `move=1`, `use=2`; `bedA=1`, `bedB=2`.

Sau đó, thêm cạnh `combine → use-check` trên chính bản sao đang xét. Dự đoán `strandedStates` mới. Giải thích một rủi ro trải nghiệm mà sửa đúng về đồ thị vẫn chưa giải quyết.

Đầu ra: danh sách ba trạng thái, kết quả sau sửa và một kiểm tra cần làm trong engine.

### Bài 5 — Ngân sách nhịp không phải số đo

Từ `plan` cơ sở, thêm node `rest-two` loại `rest`, không giới thiệu hay cấp cờ, không có điều kiện, tải `[0,0,0]`, ngân sách `[6,12]`, đi tiếp tới `combine`.

Thay mọi cạnh đi tới `combine` từ `rest` và `lookout` bằng cạnh đi tới `rest-two`. Các cạnh khác giữ nguyên.

Tính ngân sách tuyến chính và tuyến ban công, cùng chuỗi nhịp cao dài nhất theo ngưỡng tổng tải từ 5. Trả lời vì sao kết quả không bảo đảm người chơi thật sẽ nghỉ thêm 6–12 giây.

Đầu ra: bốn cận thời gian, hai giá trị chuỗi nhịp cao và giới hạn diễn giải.

### Bài 6 — Đọc dữ liệu thăm dò mà không “chứng minh” màn hay

Dữ liệu **tổng hợp**, bốn lượt độc lập ở cùng một bản dựng:

| Lượt | Kết quả | Thời gian tác vụ hoạt động | Ghi chú |
| --- | --- | --- | --- |
| P01 | Hoàn thành | 110 giây | Không mở gợi ý bổ sung |
| P02 | Hoàn thành | 165 giây | Tự mở hướng dẫn trong trò chơi |
| P03 | Tự nguyện dừng | 70 giây trước khi dừng | Không cung cấp lý do |
| P04 | Không thể tiếp tục | 35 giây trước khi dừng | Motor mắc vào góc khối, đã tái hiện được |

Tính số lượt hoàn thành, trung bình thời gian **chỉ của lượt hoàn thành**, và số lượt hoàn thành có mở hướng dẫn. Nêu hai điều không thể kết luận. Đề xuất hai hành động tiếp theo khác nhau cho P03 và P04 mà không ép P03 nói lý do hoặc tiếp tục.

Đầu ra: ba số, hai giới hạn và hai hành động.

<details>
<summary>Đáp án và lập luận để tự đối chiếu sáu bài</summary>

**Bài 1.** Một đáp án hợp lệ nêu: người mới trong camera từ trên xuống; đi đến và dùng đối tượng; nước không cạn; A/B phải có xác nhận riêng; bàn giao chỉ thắng sau hai cờ; dùng sai không mất tài nguyên; chưa dạy quản lý nước hữu hạn; ba phút là ước lượng; quan sát cách tìm B và cách nhận ra trạng thái đã tưới. Cần thêm cách xem lại mục tiêu nếu bản mô tả chỉ đưa một lời nhắc ban đầu. “Đẹp” cần một định hướng cụ thể như mốc nhà kính nổi bật nhưng không che tương tác, rồi được đánh giá bằng cách khác; không dùng nó làm điều kiện thắng.

**Bài 2.** `combine:move` và `move-check:move`. Tuyến tắt vẫn có thể tới phần giới thiệu `use`, tưới A/B và qua cổng. Cờ giới thiệu chỉ phục vụ kiểm tra thiết kế, không chặn hành động. Một cách sửa là bỏ cạnh tắt; cách khác là đặt một cơ hội điều khiển/giới thiệu tương đương ngay trên tuyến tắt trước `move-check`. Chỉ đổi `needSkills` để xóa cảnh báo mà không thay trải nghiệm không giải quyết vấn đề.

**Bài 3.** `combine:use` và `use-check:use`. Bộ phân tích xét cả đường không lên ban công. Việc người thử đều tự chọn cùng nhánh chưa loại được tuyến hợp lệ còn lại. Cách sửa nhỏ là khôi phục phần giới thiệu `use` trên tuyến chính, giữ ban công là cơ hội củng cố hoặc quan sát. Nếu muốn hai tuyến đều dạy, phải thiết kế và kiểm tra hai cơ hội tương đương, không mặc định “có biển ở đâu đó” là đủ.

**Bài 4.** Ba trạng thái là `combine|3|2`, `lookout|3|0` và `rest|3|0`. Ở tuyến tắt, người chơi đã đi qua hai đoạn giới thiệu nhưng chưa tưới A. Hoàn thành B chỉ cho cờ B; cổng cuối vẫn đóng. Thêm đường từ `combine` về `use-check` làm `strandedStates = []` trong mô hình. Tuy vậy, đường quay có thể không nhìn thấy hoặc buộc đi vòng quá dài; cần kiểm tra vị trí thật, mốc dẫn hướng và lời nhắc A còn thiếu. Đồ thị đúng không tự tạo cảm giác đường hồi phục rõ ràng.

**Bài 5.** Tuyến chính: `88+6` đến `180+12`, tức **94–192 giây**. Tuyến ban công: **104–217 giây**. Cả hai vẫn có chuỗi nhịp cao dài nhất **1**, vì node mới không cao và phần `combine` là nhịp cao đơn lẻ. Khoảng thời gian chỉ là con số nhóm gán; nếu người chơi chạy xuyên node hoặc dành thời gian đọc, thời gian thật khác. Nếu muốn buộc chờ, đó là cơ chế mới cần lý do, khả năng bỏ qua/hỗ trợ và kiểm tra riêng; không phải hệ quả tự nhiên của nhãn `rest`.

**Bài 6.** Có **2/4 lượt hoàn thành** trong bộ dữ liệu tổng hợp. Trung bình có điều kiện trên hai lượt hoàn thành là `(110+165)/2 = 137,5 giây`. Có **1 lượt hoàn thành** mở hướng dẫn trong trò chơi. Không được nói mọi người thường hoàn thành trong 137,5 giây, không được suy P03 thấy chán, và không được coi P02 không hiểu chỉ vì dùng trợ giúp. Với P03, tôn trọng việc dừng, ghi kết quả chưa hoàn thành có kiểm duyệt theo lý do chưa biết và chỉ hỏi thêm nếu họ muốn chia sẻ. Với P04, sửa/retest lỗi motor đã tái hiện trước khi diễn giải thời gian đó là khó khăn về thiết kế. Không thay hai lượt dừng bằng 180 giây để tạo trung bình giả.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `bedAConfirmed` trung thực hơn `playerUnderstandsUse`?
2. Khác biệt giữa `needSkills` và `needFacts` là gì?
3. Khi nào nhánh tùy chọn làm hỏng chuỗi giới thiệu?
4. Vì sao có một đường thắng không đủ loại trừ bế tắc?
5. Một node có tải `[0,0,3]` có chắc là khoảng nghỉ không?
6. `shortestRoute` trong chương trình ngắn nhất theo đại lượng nào?
7. Ngân sách 88–180 giây có ý nghĩa gì, và không có ý nghĩa gì?
8. Nếu người chơi mất 60 giây ở B, cần kiểm tra những giả thuyết nào trước khi gọi đoạn đó quá khó?

Tự trả lời bằng một ví dụ cụ thể của nhà kính. Nếu không nêu được trạng thái hệ thống và bằng chứng quan sát, quay lại bản tóm tắt thay vì thêm cơ chế mới.

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. `bedAConfirmed` mô tả sự thật hệ thống có thể kiểm thử: kết quả tưới A đã được chấp nhận. `playerUnderstandsUse` gán một kết luận về con người mà một lần bấm hoặc hoạt ảnh không chứng minh; cần thêm cơ hội áp dụng độc lập và quan sát tự nguyện.
2. `needSkills` chỉ phát hiện cơ hội chuẩn bị bị bỏ qua và vẫn cho phép duyệt để lộ lỗi. `needFacts` là cổng tiến trình thật trong mô hình: thiếu A hoặc B thì không vào trạng thái đích; không được dùng cảnh báo hướng dẫn để thay thế cổng này.
3. Khi một nhánh có thể bỏ qua lại giữ cơ hội giới thiệu bắt buộc duy nhất trước đoạn áp dụng. Người đi tuyến chính vẫn có thể nhận cờ tưới trong mô hình nhưng thiếu chuẩn bị, nên cần đưa giới thiệu lên tuyến bắt buộc hoặc cung cấp cơ hội tương đương trên mọi tuyến hợp lệ.
4. Tồn tại một tuyến thắng chỉ nói người chọn đúng tuyến có thể hoàn thành. Còn một nhánh một chiều thiếu cờ A vẫn có thể dẫn đến bế tắc; duyệt ngược từ các đích tìm được những trạng thái có thể tới mà không còn đường thắng, trong phạm vi biến/cạnh đã mô hình hóa.
5. Không. `[0,0,3]` nghĩa là yêu cầu thông tin được nhóm đánh cao dù vận động và quyết định thấp; nhiều chữ vẫn có thể gây tải. Tổng 3 không vượt bộ lọc 5 của bài, nhưng bộ lọc đó không đo mệt mỏi hoặc tự xác nhận nhãn `rest`.
6. Theo số cạnh nhịp trong đồ thị trạng thái, vì phép duyệt dùng hàng đợi theo bề rộng. Một tuyến ít cạnh hơn có thể dài hơn về không gian hoặc thời gian ước lượng; tên `shortestRoute` không chứng minh tuyến nhanh nhất hay dễ đọc nhất.
7. Đó là tổng cận ngân sách các nhịp của tuyến chính do nhóm đặt để thảo luận. Nó không phải số đo, khoảng tin cậy, giới hạn thời gian gameplay hay bảo đảm mọi người thật hoàn thành trong khoảng đó; phải ghi riêng thời gian hoạt động, pause và điều kiện quan sát khi thử.
8. Kiểm tra họ có nhận ra B còn thiếu và tìm được đường không, điểm neo/gợi ý có ổn định không, motor và phương án đầu vào có hoạt động không, đồng hồ có gộp pause hay gián đoạn không. Sau đó hỏi trung lập nếu người chơi muốn chia sẻ; 60 giây có thể là khám phá hoặc lỗi triển khai, không tự chứng minh kỹ năng thấp hay đoạn quá khó.

</details>

## Checklist nghiệm thu

- [ ] Mục tiêu bắt buộc mô tả hành động, điều kiện xác nhận và đường kết thúc.
- [ ] Nêu rõ người chơi đầu vào, thao tác mới và điều chưa dạy trong màn.
- [ ] Mỗi nhịp có vai trò, không chỉ có số phòng hoặc tên vật thể.
- [ ] Phần kiểm tra có cơ hội chuẩn bị trên mọi tuyến bắt buộc hợp lệ.
- [ ] Nhánh tùy chọn không giữ tri thức hoặc tài nguyên bắt buộc duy nhất.
- [ ] Khoảng lắng đã xét cả tải vận động, quyết định và thông tin.
- [ ] Ước lượng thời gian được ghi là giả thuyết, tách khỏi đồng hồ hoặc giới hạn gameplay.
- [ ] Cổng cuối kiểm tra trạng thái đã xác nhận, dùng sớm cho biết điều còn thiếu.
- [ ] Đã thử đường thẳng, đường vòng, quay lại và các trường hợp thiếu cờ.
- [ ] Phân biệt kết quả bộ phân tích với kiểm tra motor/camera/UI thật.
- [ ] Có nhiệm vụ thử trung lập, quyền dừng và kế hoạch dữ liệu tối thiểu.
- [ ] Mọi thay đổi camera, điều khiển, va chạm hoặc mỹ thuật đều có danh sách kiểm tra hồi quy.

Checklist là cách giữ cuộc trao đổi cụ thể, không phải giấy chứng nhận màn hấp dẫn hoặc tiếp cận được với tất cả mọi người.

## Tài liệu tham khảo

Các nguồn sau đã được đối chiếu khi soạn bài. Các sơ đồ, số liệu, thang tải, mã và bài tập nhà kính là mô hình giảng dạy tự xây dựng, không phải thông số chuẩn hoặc dữ liệu người chơi lấy từ những nguồn này. Tài liệu engine trực tuyến có thể đổi; chọn phiên bản phù hợp trước khi dùng API.

1. [Epic Games — Project Setup and Level Blockout](https://dev.epicgames.com/documentation/en-us/unreal-engine/designer-01-project-setup-and-level-blockout-in-unreal-engine). Phác ý tưởng, node mapping, hành động của người chơi và dựng hình học thô. Dùng để hiểu quy trình thử sớm, không phải chép kích thước của một màn mẫu thành chuẩn chung.
2. [Epic Games — Complete the Level](https://dev.epicgames.com/documentation/en-us/unreal-engine/designer-10-complete-the-level-in-unreal-engine). Điều kiện thắng và đóng vòng gameplay. Bài nhà kính chỉ sử dụng ý tưởng kiểm tra cổng hoàn thành, không yêu cầu những cơ chế khác trong chuỗi hướng dẫn.
3. [Godot 4.5 — Prototyping levels with CSG](https://docs.godotengine.org/en/4.5/tutorials/3d/csg_tools.html). Một lựa chọn dựng khối thô và các giới hạn của CSG. Trang có cảnh báo trạng thái cập nhật; đối chiếu thêm hành vi trong bản Godot thực tế của dự án trước khi chọn công cụ.
4. [Xbox XAG 109 — Objective clarity](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-109-objective-clarity). Khả năng xem lại nhiệm vụ, tiến trình và hướng dẫn. Hữu ích để kiểm tra mục tiêu không chỉ xuất hiện thoáng qua hoặc phụ thuộc trí nhớ của lời nhắc đầu màn.
5. [Xbox XAG 107 — Input](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-107-input). Các phương án điều khiển và vấn đề vượt ra ngoài đổi nút. Dùng để đặt câu hỏi về yêu cầu thao tác của màn, không suy tuân thủ từ bộ kiểm thử JavaScript.
6. [GDC Vault — Dan Taylor, Ten Principles for Good Level Design](https://www.gdcvault.com/play/1017803/Ten-Principles-for-Good-Level). Bài nói của người thực hành về nguyên tắc thiết kế màn. Trang đã xác minh tên, diễn giả và phạm vi; đây là tài liệu mở rộng, không phải nguồn chứng minh các ngưỡng hoặc mẫu giới thiệu–thử–kết hợp tự xây trong bài.
