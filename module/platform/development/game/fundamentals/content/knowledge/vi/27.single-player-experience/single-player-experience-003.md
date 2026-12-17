# Kết hợp khám phá, chiến đấu, giải đố và kể chuyện khi phù hợp

> **Trọng tâm bài học:** Kết hợp khám phá, thử thách hành động tùy chọn, giải đố và kể chuyện theo một mục đích trải nghiệm chung; kiểm tra cả đường hoàn thành, khả năng quay về và lời hứa được bỏ nhánh phụ.
> **Nguyên tắc cốt lõi:** Mỗi hoạt động có chủ sở hữu và hợp đồng vào–ra rõ ràng, còn sự thật tiến trình chỉ đổi khi miền có thẩm quyền xác nhận; độ dài cảnh chuyện hay callback trình bày không được tự trở thành điều kiện hoặc phần thưởng ngầm.

## Mục tiêu học tập

Sau khi hoàn thành bài, bạn có thể:

1. Giải thích tại sao một hoạt động xuất hiện ở một đoạn cụ thể và khi nào nên loại bỏ nó.
2. Phân biệt đồ thị điều kiện hoàn thành với đường biểu diễn nhịp độ do người thiết kế dự kiến.
3. Thiết kế nhánh khám phá, kể chuyện và thử thách tùy chọn mà không bí mật biến phần thưởng của nhánh thành điều kiện bắt buộc.
4. Viết hợp đồng bàn giao input, trạng thái, camera, thời gian và tiến trình giữa hai hoạt động.
5. Chạy một bộ kiểm tra đồ thị hữu hạn, đọc riêng kết quả “có đường hoàn thành”, “có trạng thái mắc kẹt” và “chưa biết do giới hạn duyệt”.
6. Phân biệt kết quả của mô hình với bằng chứng cần thu trong bản dựng có hình ảnh, âm thanh và người chơi thật.

## 1. Bối cảnh và kiến thức đầu vào

Một trò chơi chơi đơn không hay hơn chỉ vì có đủ bốn nhãn hoạt động. Một đoạn khám phá có thể làm người chơi muốn tìm câu trả lời; một câu đố cho họ thao tác với điều vừa nhận ra; một cảnh kể chuyện cho thấy hệ quả. Nhưng thêm một thử thách phản xạ vào giữa hai việc ấy cũng có thể phá hỏng nhịp, làm mất thông tin, hoặc buộc người thích câu chuyện phải vượt qua một kỹ năng không thuộc lời hứa của trò chơi.

Bài này trình bày cách **kết hợp có chủ đích**, không phải cách nhồi đủ thể loại vào mọi màn. Các ví dụ dùng nhà kính hư cấu, câu đố van nước, nhật ký và cuộc thi ghi điểm vô hại. “Chiến đấu” trong tên chủ đề được xem như một loại thử thách hành động có nhịp chuẩn bị–phản hồi–hồi phục trong một số trò chơi. Bài không triển khai vũ khí hay mô phỏng hành vi gây hại. Ở nguyên mẫu thực hành, vai trò tạo áp lực thao tác được thay bằng cuộc thi đóng dấu ghi điểm, hoàn toàn có thể bỏ qua.

Bạn nên biết hàm, mảng, đối tượng, tập hợp, vòng lặp và kiểm tra điều kiện trong JavaScript. Phần mã giải thích lại phép gộp cờ bit cần dùng. Không cần có một engine, tài khoản mạng hoặc tài nguyên đồ họa. Chương trình chỉ dựng và kiểm tra mô hình trong bộ nhớ, không mở cửa sổ hay ghi dữ liệu lưu.

Điều kiện “đã giải được câu đố” trong mô hình là một sự kiện miền đã được xác nhận. Nó không phải bằng chứng rằng chương trình đã mô phỏng hình học van nước, đo khả năng quan sát hay chứng minh người chơi đã hiểu lời thoại.

## 2. Bắt đầu từ công việc của người chơi, không từ danh sách tính năng

### 2.1. Bốn loại hoạt động đặt ra bốn câu hỏi khác nhau

| Hoạt động | Câu hỏi người chơi đang giải quyết | Đầu vào thiết kế quan trọng | Dấu hiệu hoạt động đang làm đúng việc |
|---|---|---|---|
| Khám phá | “Có gì ở đây, đi đâu, thứ nào đáng chú ý?” | Không gian, đường trở lại, điểm định hướng, thông tin có thể nhận ra | Có cơ hội tìm điều hữu ích mà không chỉ đi theo mũi tên |
| Thử thách hành động | “Thực hiện điều đã hiểu trong điều kiện động thế nào?” | Quy tắc đọc được, thao tác, thời điểm, phản hồi, cách thử lại | Thất bại có nguyên nhân có thể đọc và lần thử sau có lựa chọn khác |
| Giải đố | “Quan hệ nào giữa các quy tắc đưa tới kết quả?” | Điều kiện, trạng thái, thao tác thử, phản hồi giả thuyết | Người chơi có thể kiểm tra suy luận, không phải đoán một mã không có dữ kiện |
| Kể chuyện | “Vì sao việc này quan trọng và điều gì đã thay đổi?” | Ngữ cảnh, lựa chọn, nhân vật, môi trường, hệ quả | Thông tin liên quan tới việc đang làm, không chỉ chặn đường bằng văn bản |

Đây là cách phân loại phục vụ thiết kế bài học, không phải định nghĩa duy nhất của các thể loại. Một thao tác có thể phục vụ nhiều vai trò. Quan sát dấu nước trên chậu vừa là khám phá môi trường, vừa cung cấp dữ kiện giải đố, vừa gợi chuyện về người từng chăm cây.

Không nhất thiết tạo bốn màn hình độc lập. Cần biết tại một thời điểm **yêu cầu chủ đạo** là gì. Nếu người chơi đang đọc một chi tiết nhỏ trong nhật ký mà hệ thống đồng thời yêu cầu phản xạ nhanh, hai yêu cầu có thể tranh nhau cùng một kênh chú ý.

### 2.2. Một động từ dùng lại có giá trị hơn một minigame không liên quan

Giả sử động từ trung tâm của trò chơi là “đổi hướng dòng nước”.

- Khi khám phá, người chơi theo vệt ẩm để tìm nhánh ống.
- Khi giải đố, họ xoay van để đưa nước tới đúng luống.
- Trong cuộc thi tùy chọn, họ xác nhận những luống đã được kiểm tra theo nhịp dễ đọc.
- Trong chuyện kể, người làm vườn nhận ra một giống cây cũ sống lại vì hệ thống nước đã được sửa.

Quan hệ ở đây không nằm ở việc mọi đoạn dùng cùng màu xanh. Nó nằm ở **quy tắc và hệ quả dùng chung**. Câu chuyện phản ứng với một kết quả thật; cuộc thi không cần tạo ra một bộ điều khiển khác; khám phá có lý do ngoài thu thập đồ trang trí.

Ngược lại, một màn chơi yêu cầu giải mê cung số, chơi nhạc, rồi mở một bảng quản lý kinh tế chỉ để “đa dạng” có thể tăng chi phí học mà không tăng ý nghĩa. Có thể làm như vậy nếu sự thay đổi chính là lời hứa của trò chơi, nhưng phải chủ động chấp nhận chi phí giao diện, hướng dẫn, lưu trạng thái và kiểm thử.

Khung MDA phân biệt cơ chế, hành vi nảy sinh khi các cơ chế tương tác và trải nghiệm mong muốn. Có thể dùng nó như một cách tự hỏi: thay đổi một quy tắc đang giúp trải nghiệm nào, và có làm hỏng quan hệ với hệ thống khác không? Nó không đưa ra công thức đảm bảo một hỗn hợp hoạt động sẽ vui. [MDA — Hunicke, LeBlanc và Zubek](https://users.cs.northwestern.edu/~hunicke/MDA.pdf)

### 2.3. Phép thử để quyết định có nên thêm hoạt động

Trước khi thêm, viết câu trả lời một dòng cho từng mục:

1. **Mục đích:** Tạo tò mò, kiểm tra kỹ năng, cho thấy hệ quả hay cho người chơi đổi nhịp?
2. **Liên hệ:** Nó dùng lại kiến thức, không gian hoặc động từ nào?
3. **Điều kiện vào:** Người chơi đã có đủ thông tin và có thể từ chối không?
4. **Kết quả:** Sự thật nào thay đổi, ai có quyền xác nhận?
5. **Chi phí:** Cần input, camera, UI, tài nguyên, lưu và hỗ trợ nào mới?
6. **Đường ra:** Hoàn thành, hủy, thử sai, bỏ qua hoặc tải lại thì đi đâu?
7. **Bằng chứng:** Cần thử gì để biết mục đích trên có đạt?

Nếu mục đích chỉ là “để có chiến đấu/giải đố”, hãy thử bỏ hoạt động khỏi sơ đồ. Nếu trải nghiệm rõ hơn và không mất điều cốt lõi, việc bỏ bớt là một quyết định thiết kế hợp lệ.

## 3. Kết hợp theo quan hệ, không theo tỷ lệ cố định

### 3.1. Nối tiếp, xen kẽ và chồng lớp

Có ba mẫu thường hữu ích:

**Nối tiếp:** Khám phá → giải đố → thấy hệ quả. Mỗi đoạn có input và mục tiêu tương đối rõ. Mẫu dễ hướng dẫn nhưng có nguy cơ thành dây chuyền “đến phòng mới, làm một bài, xem một cảnh”.

**Xen kẽ:** Mở một vùng mới cho phép khám phá và đọc chuyện theo thứ tự tùy chọn, rồi các nhánh gặp lại ở câu đố chính. Mẫu cho quyền chủ động nhưng cần kiểm tra các thứ tự khác nhau, câu thoại điều kiện và đường quay về.

**Chồng lớp:** Một câu chuyện môi trường được nhận ra trong khi người chơi đang khám phá hoặc thao tác. Mẫu có thể ít gián đoạn, nhưng thông tin bắt buộc không nên chỉ tồn tại trong một tín hiệu dễ bỏ lỡ. Ví dụ, tiếng nước gợi ý hướng ống có thể đi kèm dấu dòng chảy và bản ghi có thể mở lại.

Không có tỷ lệ chuẩn như “40% khám phá, 30% hành động”. Tỷ lệ thời gian thực tế phụ thuộc người chơi, hỗ trợ họ chọn, số lần thử, ngôn ngữ, thiết bị và việc họ có đi nhánh phụ hay không. Một biểu đồ thời lượng trước khi thử là **giả thuyết sản xuất**, không phải số đo trải nghiệm.

### 3.2. Dùng nhịp thở mà không biến thành thời gian chờ

Sau một câu đố nhiều trạng thái, một đoạn đi ngắn với thay đổi môi trường có thể cho phép người chơi nhìn lại kết quả. “Đổi nhịp” không có nghĩa bắt họ đứng chờ cửa mở 20 giây.

Một đoạn hồi nhịp có thể cho họ:

- Tự đi qua luống vừa có nước trở lại.
- Đọc phản ứng ngắn của nhân vật khi muốn.
- Chọn tham gia hoặc bỏ cuộc thi bên lề.
- Kiểm tra bản đồ và quyết định nhánh tiếp theo.
- Lưu hoặc rời phiên ở một điểm có trạng thái rõ ràng.

Nếu đoạn kể chuyện không có lựa chọn điều khiển, hãy định nghĩa cách tạm dừng, tua tới hoặc xem tóm tắt. Không để bộ đếm thất bại của một thử thách khác tiếp tục chạy âm thầm trong lúc người chơi đọc, trừ khi đó là quy tắc có chủ đích, được trình bày rõ và có phương án phù hợp với phạm vi tiếp cận của trò chơi.

### 3.3. Biết chuyện, đã thấy chuyện và sự thật thế giới không đồng nghĩa

Ba câu sau phải được mô hình hóa riêng:

- Hệ thống đã mở quyền truy cập bản ghi về van.
- Bản ghi đã được hiển thị thành công trong giao diện.
- Người chơi đã hiểu quan hệ giữa van và dòng nước.

Câu đầu có thể là trạng thái trò chơi. Câu thứ hai cần xác nhận từ lớp trình bày, nếu muốn đo. Câu thứ ba không thể suy ra chỉ từ một callback hoặc số giây mở bảng.

Tương tự, cờ `REPORT` trong ví dụ chỉ nghĩa **kết quả chính đã được ghi nhận và một bản tóm tắt cần thiết đã được cung cấp**. Cờ này không có nghĩa người chơi đã đọc từng dòng hoặc đồng ý với nhân vật. Chọn xem bản dài hay bản ngắn đều không thay đổi việc luống cây đã có nước.

Nếu một lựa chọn đối thoại thật sự làm thay đổi thế giới, hãy đặt tên sự thật theo quyết định, chẳng hạn `waterSharedWithNeighbor`, thay vì theo phương tiện như `cutsceneFinished`.

## 4. Hai sơ đồ cần có: tiến trình và trải nghiệm dự kiến

### 4.1. Đồ thị điều kiện trả lời “cái gì có thể xảy ra”

Một đỉnh có thể là vị trí hoặc giai đoạn hoạt động. Một cạnh là hành động hợp lệ khi các điều kiện đủ. Nếu vật phẩm, cờ chuyện hoặc quyết định ảnh hưởng cạnh, trạng thái phải bao gồm chúng.

Trong bài:

`trạng thái = (đỉnh hiện tại, tập sự thật đã xác nhận)`

Hai người đứng ở cùng “ngã rẽ” nhưng chỉ một người đã lấy bản đồ không nhất thiết có cùng lựa chọn. Kiểm tra chỉ các đỉnh không gian dễ bỏ sót sự khác biệt này.

Ba câu hỏi độc lập:

1. Từ khởi đầu có ít nhất một đường hoàn thành không?
2. Mọi trạng thái có thể tới có còn ít nhất một đường hoàn thành không?
3. Khi bỏ hoạt động đã hứa là tùy chọn, người chơi còn hoàn thành được không?

Câu 1 đúng không đảm bảo câu 2 hoặc 3 đúng. Một nhánh phụ có thể là ngõ cụt. Một huy hiệu “tùy chọn” có thể bị vô tình dùng làm khóa cửa cuối. Cả hai đều có thể tồn tại trong một màn vẫn có đường thắng.

### 4.2. Biểu đồ trải nghiệm trả lời “ta hy vọng người chơi cảm thấy gì”

Đặt cạnh sơ đồ tiến trình một bảng ghi:

| Nhịp | Việc chủ đạo | Câu hỏi thiết kế | Bằng chứng cần thu sau này |
|---|---|---|---|
| Đến ngã rẽ | Khám phá | Có hiểu hai đường đều có thể quay lại không? | Quan sát quyết định và hỏi lại khi thích hợp |
| Thấy sơ đồ nước | Khám phá gắn dữ kiện | Có phân biệt đường ống đang hoạt động không? | Kiểm tra trong build, không chỉ đọc cờ MAP |
| Thử van | Giải đố | Phản hồi có giúp sửa giả thuyết không? | Chuỗi thao tác, phản hồi nhìn thấy, lời giải thích tự nguyện |
| Luống cây có nước | Hệ quả/câu chuyện | Có nhận ra thay đổi do hành động của mình? | Thử trình bày và tác vụ nhận biết |
| Chọn nhánh bên lề | Quyền chủ động | Có cảm thấy được bỏ qua thật không? | Lựa chọn có/không, phỏng vấn không dẫn dắt |
| Rời khu | Kết thúc nhỏ | Có biết mình đã hoàn thành điều gì? | Tóm tắt mục tiêu và trạng thái thực |

Không biến một bảng đo số lần hoàn thành thành bằng chứng trực tiếp cho cảm xúc. Ít lần thử hơn có thể do câu đố rõ hơn, nhưng cũng có thể do người chơi đã biết lời giải, được trợ giúp hoặc vô tình bỏ qua hệ thống.

### 4.3. Sơ đồ phối hợp của nguyên mẫu

```mermaid
flowchart TD
    A["Giới thiệu: bản dài hoặc tóm tắt"] --> B["Ngã rẽ khám phá"]
    B --> C["Nhật ký phụ, quay lại được"]
    C --> B
    B --> D["Khảo sát sơ đồ nước"]
    D --> E["Câu đố van"]
    E -->|"Thử sai, không mất dữ kiện"| E
    E -->|"Quay lại khảo sát"| B
    E -->|"Kết quả được xác nhận"| F["Ghi nhận luống cây có nước"]
    F --> G["Bản chuyện dài hoặc tóm tắt"]
    G --> H["Vườn sau khi sửa"]
    H -->|"Tự chọn"| I["Cuộc thi ghi điểm vô hại"]
    I -->|"Xong, thử chưa đạt hoặc rời"| H
    H --> J["Kết thúc khu"]
```

Nhánh nhật ký là tùy chọn về độ sâu câu chuyện. Nhánh cuộc thi là tùy chọn về thao tác và huy hiệu. Dữ kiện tối thiểu của câu đố không được giấu chỉ trong nhật ký phụ; kết thúc khu không được đòi huy hiệu.

## 5. Hợp đồng bàn giao giữa các hoạt động

### 5.1. Bảng hợp đồng tối thiểu

| Mục | Câu hỏi cần quyết định trước | Ví dụ của nhà kính |
|---|---|---|
| Chủ sở hữu input | Ai nhận xác nhận/hủy, thao tác cũ có bị mang sang không? | Lệnh đang chờ giữ quyền; đóng bảng cần quy tắc nhả nút trước khi hành động tiếp |
| Trạng thái miền | Kết quả nào được xác nhận và ai viết? | Hệ thống câu đố xác nhận WATER; UI chỉ hiển thị |
| Tiến trình | Kết quả nào thuộc đường chính, cái nào chỉ làm giàu? | REPORT cần cho kết thúc; LORE và BADGE không cần |
| Camera | Góc nhìn có đổi không, có đảm bảo đường đi còn đọc được? | Trả camera về trạng thái chơi sau bảng chuyện, có tùy chọn giảm chuyển động |
| Thời gian | Đồng hồ nào chạy/tạm dừng? | Thời lượng trong mô hình chỉ là ước lượng; không có deadline ẩn |
| Âm thanh/văn bản | Thông tin bắt buộc có kênh thay thế và mở lại không? | Tóm tắt kết quả hiện trong nhật ký, không chỉ một câu nói |
| Lưu/tải | Cần khôi phục sự thật hay tiến độ trình bày? | Lưu WATER/REPORT; không khôi phục một ticket UI đang bay |
| Thoát/lỗi | Hủy, thiếu asset hoặc scene đổi thì sao? | Hủy ticket không grant cờ; callback epoch cũ bị bỏ |
| Kiểm thử | Điều gì đã và chưa được chứng minh? | Test mô hình không chứng minh camera/UI đã hoàn nguyên thật |

### 5.2. Yêu cầu, chuẩn bị, xác nhận, trình bày

Không nối trực tiếp “người chơi bấm xác nhận” với “đã giải câu đố”.

Một chuỗi tốt hơn:

1. Input tạo ý định thao tác.
2. Miền câu đố kiểm tra điều kiện và lời giải.
3. Nếu hợp lệ, miền công bố một kết quả duy nhất.
4. Bộ điều phối chuyển giai đoạn theo kết quả.
5. Camera, UI, âm thanh phản ứng với snapshot mới.
6. Việc phát lại một hiệu ứng không được phát thưởng lần nữa.

Mẫu mã ở phần sau bắt đầu từ **hành động miền hợp lệ đã được adapter xác nhận**, không chứa bước mô phỏng câu đố thật. Cụ thể, `solveValves` là tên hành động sau khi logic van đã xác nhận. Đừng phơi hàm này thành nút “bỏ qua mọi kiểm tra” trong bản dựng.

### 5.3. Hủy và callback muộn

Người chơi có thể mở bảng chuyện rồi tải checkpoint. Một callback “đã xong bảng” của phiên cũ có thể tới sau. Nếu callback ấy vẫn grant cờ hoặc mở cửa, trạng thái mới bị thay đổi bởi hoạt động đã hết quyền.

Ticket trong ví dụ mang epoch, revision và một số thứ tự. Bộ điều phối còn yêu cầu đúng đối tượng ticket đang giữ, nên bản sao có cùng trường cũng không đủ. Đây là hợp đồng nội bộ trong một tiến trình JavaScript, không phải cơ chế xác thực mạng.

**Hủy trước commit** không thay đổi sự thật. **Tải lại** thay epoch và bỏ ticket đang chờ. **Giao callback lần hai** không grant lần hai. Các thao tác này chỉ bảo vệ mô hình; engine vẫn phải hủy hoặc vô hiệu hóa tác vụ hình ảnh/âm thanh liên quan.

### 5.4. Lưu ý riêng với kể chuyện

Một công cụ viết truyện có thể quản lý lựa chọn và biến điều kiện; một engine quản lý phần còn lại của trò chơi. Hai phía cần một chủ sở hữu rõ cho cùng một sự thật.

Tài liệu ink mô tả lựa chọn, nhánh nối lại và biến mà runtime có thể đọc/ghi. Có thể dùng chúng để phản ứng với thế giới, nhưng cần quyết định ai được thay đổi từng biến. Đừng để cả script chuyện lẫn callback animation tự cộng cùng một phần thưởng. [Writing with ink — inkle](https://github.com/inkle/ink/blob/master/Documentation/WritingWithInk.md)

## 6. Sản phẩm mẫu: khôi phục dòng nước trong Nhà kính nhỏ

### 6.1. Dữ kiện đầu vào đầy đủ

Có tám đỉnh: `brief`, `fork`, `archive`, `valves`, `rest`, `garden`, `contest`, `exit`.

Có sáu cờ:

| Cờ | Giá trị | Nghĩa chính xác |
|---|---:|---|
| BRIEF | 1 | Mục tiêu cơ bản đã được cung cấp ở đầu khu |
| MAP | 2 | Đã có sơ đồ nước trong nhật ký |
| WATER | 4 | Miền câu đố đã xác nhận khôi phục nước |
| REPORT | 8 | Kết quả đã được ghi nhận, có bản tóm tắt cần thiết |
| LORE | 16 | Đã lấy bản ghi mở rộng từ nhánh phụ |
| BADGE | 32 | Đã có huy hiệu của cuộc thi tùy chọn |

`facts = 15` nghĩa có BRIEF, MAP, WATER, REPORT. `facts = 63` nghĩa có cả sáu cờ. Phép OR gộp sự thật và không cộng phần thưởng lặp. BADGE chỉ là một huy hiệu boolean, không phải tổng điểm của nhiều lần thi.

Quy tắc:

- Khởi đầu ở `brief`, không có cờ.
- Giới thiệu dài và tóm tắt đều đưa tới `fork`, grant BRIEF.
- Khảo sát từ `fork` đưa tới `valves`, grant MAP.
- Ghé `archive` rồi quay lại grant LORE; không cần cho đường chính.
- Thử sai van không mất MAP. Quay lại ngã rẽ cũng không xóa dữ kiện.
- Giải van đưa tới `rest`, grant WATER.
- Chuyện dài hoặc tóm tắt kết quả đều đưa tới `garden`, grant REPORT.
- Từ vườn, có thể kết thúc ngay hoặc vào cuộc thi.
- Thắng cuộc thi grant BADGE. Chưa đạt hoặc rời cuộc thi đều trở về vườn.
- Kết thúc chỉ đòi bốn cờ chính, không đòi LORE hay BADGE.
- Trong mô hình không có tiêu hao, thời hạn chạy ngầm, chết, reset tự động hoặc checkpoint bí mật.
- Mọi cờ là vĩnh viễn trong một lượt mô hình, trừ khi tải lại một snapshot cũ hợp lệ.

### 6.2. Sản phẩm mong đợi

**Sản phẩm bàn giao:** một file JavaScript tự chứa ở mục 7, gồm dữ liệu tám đỉnh, bộ kiểm tra đồ thị và bộ điều phối callback; khi chạy, nó in snapshot, khoảng biên tập và kết quả audit để đối chiếu với JSON chuẩn. Nghiệm thu riêng đường gọn kết thúc với bốn sự thật chính, đường mở rộng có hai phần thưởng phụ, nhánh cuộc thi thật sự tùy chọn và callback từ checkpoint cũ không còn quyền thay đổi phiên mới.

Hai trace dùng trong chương trình:

**Đường gọn:** tóm tắt mở đầu → khảo sát → giải van → tóm tắt kết quả → kết thúc.

- Trạng thái cuối: `exit:15`.
- Không thi, không nhật ký phụ, không đoạn dài.
- Khoảng thời gian biên tập cho đúng trace: 69–180 giây.

**Đường mở rộng:** giới thiệu dài → ghé nhật ký → trở về → khảo sát → thử sai van một lần → giải van → chuyện dài → vào cuộc thi → thắng → kết thúc.

- Trạng thái cuối: `exit:63`.
- Khoảng thời gian biên tập cho đúng trace: 159–372 giây.
- Khoảng này đã gồm đúng một lần thử sai; không dùng làm “thời lượng hoàn thành màn” cho mọi người chơi.

Các khoảng là số liệu hư cấu để cộng ngân sách nội dung. Không có người chơi thật hoặc phép đo engine nào đứng sau chúng. Những trace lặp thử sai tùy ý có thể kéo dài không giới hạn; đồ thị không ép người chơi chọn cạnh kết thúc.

### 6.3. Vì sao chọn cấu trúc này

1. **Cùng sự thật qua nhiều cách trình bày:** Bản dài và tóm tắt đều đưa về cùng tiến trình. Độ dài đọc không trở thành bài kiểm tra ngầm.
2. **Nhánh phụ nối lại:** Nhật ký tăng bối cảnh, không cất chìa khóa của câu đố chính.
3. **Câu đố là bước thay đổi thế giới:** WATER được xác nhận trước phản ứng kể chuyện, tránh dùng “xem hết cảnh” làm nguyên nhân khiến nước có mặt.
4. **Cuộc thi xuất hiện sau cột mốc chính:** Nó bổ sung biểu đạt kỹ năng nhưng không khóa người muốn rời khu.
5. **Có đường ra khi không thắng:** Hủy hoặc chưa đạt không phạt tiến trình đã làm.
6. **Tách mô hình và trải nghiệm:** Kiểm tra có thể chứng minh vài hợp đồng logic, nhưng không tự tuyên bố đoạn này hấp dẫn, dễ đọc hoặc phù hợp cho tất cả.

Nếu mục đích của trò chơi là một cuộc thi kỹ năng bắt buộc, điều 4 có thể được thiết kế khác. Khi đó phải đổi lời hứa, điều kiện hoàn thành và hỗ trợ tương ứng; không tiếp tục gọi nó là “tùy chọn”.

## 7. Chương trình chạy được: kiểm tra thứ tự, nhánh tùy chọn và callback cũ

Dùng Node.js có các module chuẩn `node:assert/strict`. Lưu khối mã dưới thành `activity-flow.cjs` trong thư mục thử nghiệm của bạn và chạy `node activity-flow.cjs`. Không cần cài package. Mã không đọc/ghi file, kết nối mạng, phát âm thanh hoặc tạo hiệu ứng hình ảnh.

Bản dữ liệu là fixture nội bộ của tác giả. Bộ kiểm tra kích thước, ID, cờ và khoảng thời gian giúp bắt lỗi tác giả thường gặp; nó không phải parser tổng quát cho file không tin cậy và không phải ranh giới bảo mật.

`compile` tạo bản sao riêng của dữ liệu, kiểm tra mọi chuyển trạng thái có thể tới và tạo tập snapshot hợp lệ. `audit` duyệt trạng thái bằng BFS; khi duyệt đủ, một lượt ngược đánh dấu những trạng thái còn đường tới đích. `coordinator` minh họa quyền commit giữa các hoạt động.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
function ok(value, message) { checks++; assert.ok(value, message); }
function equal(actual, expected) { checks++; assert.deepEqual(actual, expected); }
function throws(fn) { checks++; assert.throws(fn); }

const F = Object.freeze({
  BRIEF: 1, MAP: 2, WATER: 4, REPORT: 8, LORE: 16, BADGE: 32
});
const ALL = 63;
const BASE = F.BRIEF | F.MAP | F.WATER | F.REPORT;
const copy = value => JSON.parse(JSON.stringify(value));
const keyOf = s => s.node + ":" + s.facts;
const has = (facts, required) => (facts & required) === required;

function fixture() {
  const node = (id, requires) => ({ id, requires });
  const edge = (id, from, to, activity, presentation,
                requires, grants, seconds) =>
    ({ id, from, to, activity, presentation, requires, grants, seconds });
  return {
    nodes: [
      node("brief", 0), node("fork", F.BRIEF),
      node("archive", F.BRIEF), node("valves", F.BRIEF | F.MAP),
      node("rest", F.BRIEF | F.MAP | F.WATER),
      node("garden", BASE), node("contest", BASE), node("exit", BASE)
    ],
    edges: [
      edge("briefLong", "brief", "fork", "story", "long", 0,
           F.BRIEF, [20, 40]),
      edge("briefSummary", "brief", "fork", "story", "summary", 0,
           F.BRIEF, [5, 10]),
      edge("survey", "fork", "valves", "explore", "none", F.BRIEF,
           F.MAP, [25, 60]),
      edge("visitArchive", "fork", "archive", "explore", "none",
           F.BRIEF, 0, [5, 10]),
      edge("archiveReturn", "archive", "fork", "story", "summary",
           F.BRIEF, F.LORE, [20, 60]),
      edge("wrongValve", "valves", "valves", "puzzle", "none",
           F.BRIEF | F.MAP, 0, [3, 5]),
      edge("backToFork", "valves", "fork", "explore", "none",
           F.BRIEF | F.MAP, 0, [4, 8]),
      edge("solveValves", "valves", "rest", "puzzle", "none",
           F.BRIEF | F.MAP, F.WATER, [30, 90]),
      edge("reportLong", "rest", "garden", "story", "long",
           F.BRIEF | F.MAP | F.WATER, F.REPORT, [25, 50]),
      edge("reportSummary", "rest", "garden", "story", "summary",
           F.BRIEF | F.MAP | F.WATER, F.REPORT, [5, 12]),
      edge("enterContest", "garden", "contest", "contest", "none",
           BASE, 0, [2, 4]),
      edge("winContest", "contest", "garden", "contest", "none",
           BASE, F.BADGE, [25, 45]),
      edge("loseContest", "contest", "garden", "contest", "none",
           BASE, 0, [15, 25]),
      edge("leaveContest", "contest", "garden", "contest", "none",
           BASE, 0, [1, 3]),
      edge("finish", "garden", "exit", "transition", "none",
           BASE, 0, [4, 8])
    ]
  };
}

function compile(input) {
  const d = copy(input);
  const activities = new Set(["story", "explore", "puzzle",
                               "contest", "transition"]);
  const presentations = new Set(["none", "long", "summary"]);
  const mask = x => Number.isInteger(x) && x >= 0 && x <= ALL;
  const idOK = x => typeof x === "string" && /^[A-Za-z][A-Za-z0-9]*$/.test(x);
  if (!Array.isArray(d.nodes) || !Array.isArray(d.edges) ||
      d.nodes.length < 1 || d.nodes.length > 32 || d.edges.length > 128)
    throw Error("bad graph size");
  const nodes = new Map(), edges = new Map(), out = new Map();
  for (const n of d.nodes) {
    if (!idOK(n.id) || nodes.has(n.id) || !mask(n.requires))
      throw Error("bad node");
    nodes.set(n.id, Object.freeze(n)); out.set(n.id, []);
  }
  if (!nodes.has("brief") || !nodes.has("exit")) throw Error("missing endpoint");
  for (const e of d.edges) {
    if (!idOK(e.id) || edges.has(e.id) ||
        !nodes.has(e.from) || !nodes.has(e.to) ||
        !activities.has(e.activity) || !presentations.has(e.presentation) ||
        !mask(e.requires) || !mask(e.grants) ||
        !Array.isArray(e.seconds) || e.seconds.length !== 2 ||
        e.seconds.some(x => !Number.isInteger(x) || x < 0 || x > 3600) ||
        e.seconds[0] > e.seconds[1] || e.from === "exit")
      throw Error("bad edge");
    Object.freeze(e.seconds); Object.freeze(e);
    edges.set(e.id, e); out.get(e.from).push(e);
  }
  function checkState(s) {
    if (!s || Object.keys(s).sort().join(",") !== "facts,node" ||
        !nodes.has(s.node) || !mask(s.facts)) throw Error("bad state");
    if (!has(s.facts, nodes.get(s.node).requires)) throw Error("node contract");
    if (has(s.facts, F.MAP) && !has(s.facts, F.BRIEF))
      throw Error("map without brief");
    if (has(s.facts, F.WATER) && !has(s.facts, F.BRIEF | F.MAP))
      throw Error("water prerequisites");
    if (has(s.facts, F.REPORT) && !has(s.facts, F.WATER))
      throw Error("report before water");
    if (has(s.facts, F.BADGE) && !has(s.facts, BASE))
      throw Error("badge before main result");
    if (has(s.facts, F.LORE) && !has(s.facts, F.BRIEF))
      throw Error("lore before brief");
    return Object.freeze({ node: s.node, facts: s.facts });
  }
  function step(s, edgeId) {
    checkState(s);
    const e = edges.get(edgeId);
    if (!e || e.from !== s.node || !has(s.facts, e.requires))
      throw Error("action unavailable");
    return checkState({ node: e.to, facts: s.facts | e.grants });
  }
  const start = checkState({ node: "brief", facts: 0 });
  function audit(policy = {}, cap = nodes.size * (ALL + 1)) {
    if (!Number.isInteger(cap) || cap < 1 || cap > 100000)
      throw Error("bad cap");
    const allowed = e =>
      !(policy.noContest && e.activity === "contest") &&
      !(policy.noLongText && e.presentation === "long");
    const initialKey = keyOf(start);
    const states = new Map([[initialKey, start]]);
    const parent = new Map([[initialKey, null]]);
    const adj = new Map(), queue = [initialKey];
    let complete = true, firstWinner = null;
    for (let qi = 0; qi < queue.length; qi++) {
      const k = queue[qi], s = states.get(k), nextKeys = [];
      if (s.node === "exit" && firstWinner === null) firstWinner = k;
      for (const e of out.get(s.node)) {
        if (!allowed(e) || !has(s.facts, e.requires)) continue;
        const next = step(s, e.id), nk = keyOf(next);
        if (!states.has(nk)) {
          if (states.size === cap) { complete = false; continue; }
          states.set(nk, next); queue.push(nk);
          parent.set(nk, { previous: k, action: e.id });
        }
        nextKeys.push(nk);
      }
      adj.set(k, nextKeys);
    }
    let witness = null;
    if (firstWinner !== null) {
      witness = [];
      for (let k = firstWinner; parent.get(k) !== null;) {
        const p = parent.get(k); witness.push(p.action); k = p.previous;
      }
      witness.reverse();
    }
    let stranded = null;
    if (complete) {
      const reverse = new Map([...states.keys()].map(k => [k, []]));
      for (const [from, tos] of adj)
        for (const to of tos) reverse.get(to).push(from);
      const canFinish = new Set(
        [...states].filter(([, s]) => s.node === "exit").map(([k]) => k));
      const rq = [...canFinish];
      for (let i = 0; i < rq.length; i++)
        for (const p of reverse.get(rq[i]))
          if (!canFinish.has(p)) { canFinish.add(p); rq.push(p); }
      stranded = [...states.keys()].filter(k => !canFinish.has(k)).sort();
    }
    return {
      complete, canWin: firstWinner !== null ? true : complete ? false : null,
      reached: states.size, stranded,
      witness
    };
  }
  function run(actions) {
    if (!Array.isArray(actions) || actions.length > 256) throw Error("bad trace");
    let s = start, lo = 0, hi = 0;
    const trace = [keyOf(s)];
    for (const id of actions) {
      s = step(s, id);
      const e = edges.get(id); lo += e.seconds[0]; hi += e.seconds[1];
      trace.push(keyOf(s));
    }
    return { state: s, estimateSeconds: [lo, hi], trace };
  }
  const full = audit();
  if (!full.complete) throw Error("internal bound");
  const reachableKeys = new Set();
  // Independent collection for accepting only reachable checkpoint snapshots.
  const pending = [start];
  for (let i = 0; i < pending.length; i++) {
    const s = pending[i], k = keyOf(s);
    if (reachableKeys.has(k)) continue;
    reachableKeys.add(k);
    for (const e of out.get(s.node))
      if (has(s.facts, e.requires)) pending.push(step(s, e.id));
  }
  function checkpoint(s) {
    const value = checkState(s);
    if (!reachableKeys.has(keyOf(value))) throw Error("unreachable snapshot");
    return value;
  }
  return Object.freeze({
    initial: () => start, step, run, audit, checkpoint,
    edge: id => edges.get(id)
  });
}

function coordinator(model) {
  let state = model.initial(), epoch = 1, revision = 0;
  let serial = 0, pending = null;
  function view() {
    return { node: state.node, facts: state.facts, epoch, revision,
             pending: pending ? pending.action : null };
  }
  function begin(action) {
    if (pending) return { ok: false, reason: "BUSY" };
    try { model.step(state, action); }
    catch { return { ok: false, reason: "UNAVAILABLE" }; }
    pending = Object.freeze({ action, epoch, revision, serial: ++serial });
    return { ok: true, ticket: pending };
  }
  function complete(ticket) {
    if (!pending || ticket !== pending ||
        ticket.epoch !== epoch || ticket.revision !== revision)
      return { ok: false, reason: "STALE" };
    // Revalidate before publication, even though this small model is synchronous.
    const next = model.step(state, ticket.action);
    state = next; pending = null; revision++;
    return { ok: true, state: view() };
  }
  function cancel(ticket) {
    if (!pending || ticket !== pending) return false;
    pending = null;
    return true;
  }
  function restore(snapshot) {
    const next = model.checkpoint(snapshot); // Throws before any live mutation.
    state = next; pending = null; epoch++; revision++;
    return view();
  }
  return Object.freeze({ view, begin, complete, cancel, restore });
}

const model = compile(fixture());
const briefRoute = [
  "briefSummary", "survey", "solveValves", "reportSummary", "finish"
];
const richRoute = [
  "briefLong", "visitArchive", "archiveReturn", "survey", "wrongValve",
  "solveValves", "reportLong", "enterContest", "winContest", "finish"
];
const short = model.run(briefRoute);
equal(short.state, { node: "exit", facts: 15 });
equal(short.estimateSeconds, [69, 180]);
const rich = model.run(richRoute);
equal(rich.state, { node: "exit", facts: 63 });
equal(rich.estimateSeconds, [159, 372]);
const fullAudit = model.audit();
ok(fullAudit.complete); ok(fullAudit.canWin);
equal(fullAudit.stranded, []);
const compactAudit = model.audit({ noContest: true, noLongText: true });
ok(compactAudit.canWin); equal(compactAudit.stranded, []);
ok(compactAudit.witness.every(id =>
  model.edge(id).activity !== "contest" &&
  model.edge(id).presentation !== "long"));

const gatedData = fixture();
gatedData.edges.find(e => e.id === "finish").requires |= F.BADGE;
const gated = compile(gatedData);
ok(gated.audit().canWin); equal(gated.audit().stranded, []);
equal(gated.audit({ noContest: true }).canWin, false);
const trapData = fixture();
trapData.edges = trapData.edges.filter(e => e.id !== "archiveReturn");
const trapped = compile(trapData).audit();
ok(trapped.canWin);
ok(trapped.stranded.some(k => k.startsWith("archive:")));
const noSummaryData = fixture();
noSummaryData.edges = noSummaryData.edges.filter(e => e.presentation !== "summary");
const noSummary = compile(noSummaryData);
ok(noSummary.audit().canWin);
equal(noSummary.audit({ noLongText: true }).canWin, false);
const capped = model.audit({}, 2);
equal(capped.complete, false); equal(capped.canWin, null);
equal(capped.stranded, null);
throws(() => model.audit({}, 0));
throws(() => model.step(model.initial(), "finish"));
throws(() => model.run(Array(257).fill("wrongValve")));
throws(() => model.checkpoint({ node: "exit", facts: 0 }));
throws(() => model.checkpoint({ node: "brief", facts: BASE }));
const badSchema = fixture(); badSchema.edges[0].seconds = [10, 5];
throws(() => compile(badSchema));
const duplicate = fixture(); duplicate.edges.push(copy(duplicate.edges[0]));
throws(() => compile(duplicate));

const runtime = coordinator(model);
const one = runtime.begin("briefSummary");
ok(one.ok); equal(runtime.view().facts, 0);
equal(runtime.begin("briefLong").reason, "BUSY");
ok(runtime.cancel(one.ticket)); equal(runtime.view().facts, 0);
equal(runtime.complete(one.ticket).reason, "STALE");
const two = runtime.begin("briefSummary");
equal(runtime.complete(copy(two.ticket)).reason, "STALE");
ok(runtime.complete(two.ticket).ok);
equal(runtime.complete(two.ticket).reason, "STALE");
equal(runtime.view().facts, F.BRIEF);
const beforeInvalid = runtime.view();
throws(() => runtime.restore({ node: "garden", facts: 0 }));
equal(runtime.view(), beforeInvalid);
const surveying = runtime.begin("survey");
ok(surveying.ok);
runtime.restore(model.initial());
equal(runtime.complete(surveying.ticket).reason, "STALE");
equal(runtime.view().facts, 0);
for (let i = 0; i < 128; i++) {
  const r = coordinator(model);
  const first = r.begin("briefSummary");
  ok(first.ok);
  if (i % 2 === 0) {
    ok(r.cancel(first.ticket));
    equal(r.complete(first.ticket).reason, "STALE");
  } else {
    r.restore(model.initial());
    equal(r.complete(first.ticket).reason, "STALE");
  }
  for (const id of briefRoute) {
    const command = r.begin(id); ok(command.ok);
    ok(r.complete(command.ticket).ok);
    equal(r.complete(command.ticket).reason, "STALE");
  }
  equal(r.view().facts, 15);
  equal(r.view().node, "exit");
}
const beforeMutation = model.run(briefRoute);
const input = fixture(), isolated = compile(input);
input.edges.find(e => e.id === "finish").requires = ALL;
equal(isolated.run(briefRoute), beforeMutation);

console.log(JSON.stringify({
  shortState: short.state,
  shortEstimateSeconds: short.estimateSeconds,
  richState: rich.state,
  richEstimateSeconds: rich.estimateSeconds,
  fullReached: fullAudit.reached,
  noContestNoLongReached: compactAudit.reached,
  noContestNoLongCanWin: compactAudit.canWin,
  optionalGateCanWinWithoutContest: gated.audit({ noContest: true }).canWin,
  archiveTrapStates: trapped.stranded,
  capped: { complete: capped.complete, canWin: capped.canWin,
            stranded: capped.stranded },
  checks
}, null, 2));

```

### 7.1. Kết quả chuẩn của chương trình

```json
{
  "shortState": {
    "node": "exit",
    "facts": 15
  },
  "shortEstimateSeconds": [69, 180],
  "richState": {
    "node": "exit",
    "facts": 63
  },
  "richEstimateSeconds": [159, 372],
  "fullReached": 25,
  "noContestNoLongReached": 17,
  "noContestNoLongCanWin": true,
  "optionalGateCanWinWithoutContest": false,
  "archiveTrapStates": ["archive:1", "archive:3"],
  "capped": {
    "complete": false,
    "canWin": null,
    "stranded": null
  },
  "checks": 2539
}
```

Nếu thêm các kiểm tra tự viết vào cùng chương trình, tổng `checks` sẽ đổi. Đừng sửa mã chỉ để ép về con số 2.539; hãy tìm assertion hoặc dữ kiện khác với bản chuẩn. Node.js in stack trace khi có assertion thất bại.

### 7.2. Đọc cấu trúc thay vì chỉ nhìn số PASS

- `compile` tách cấu hình khỏi trạng thái phiên, tránh việc một editor sửa input làm đổi một mô hình đã khởi tạo.
- `checkState` kiểm tra cờ phụ thuộc: REPORT cần WATER; WATER cần BRIEF và MAP. Đây là bất biến do ca mẫu định nghĩa, không phải quy tắc chung cho mọi trò chơi.
- `step` kiểm tra nguồn, điều kiện cạnh và hợp đồng đỉnh đích trước khi trả một snapshot mới.
- `audit` không dùng thời gian ước lượng làm deadline. Nó chỉ xét việc một cạnh có được phép dùng hay không.
- `run` cộng thời gian cho một trace cụ thể, có giới hạn độ dài để bắt nhầm lẫn dữ liệu; không tự tìm “thời gian người chơi trung bình”.
- `checkpoint` chỉ nhận snapshot nằm trong tập trạng thái có thể tới của fixture đã biên dịch.
- `begin` chưa thay đổi cờ. `complete` mới công bố kết quả. `cancel` không giả vờ hoạt động đã xong.
- Ticket được so theo tham chiếu đối tượng và ngữ cảnh. Đây chỉ là API nội bộ cùng tiến trình; không thể dùng nguyên xi làm giao thức qua JSON hoặc qua mạng.

Dùng `facts | e.grants` vì các sự thật trong ví dụ đơn điệu trong một lượt: một khi có sơ đồ, việc đi lại không xóa sơ đồ. Nếu một câu đố cho tiêu hao chìa, thay đổi cấu hình van, mất tài nguyên hoặc nhánh chuyện loại trừ nhau, phải mở rộng trạng thái và phép chuyển tương ứng. Chỉ OR tất cả cờ sẽ làm mô hình mới sai.

### 7.3. Vì sao kiểm tra ngược cần duyệt đủ

Sau BFS, mọi cạnh đã ghi là chuyển hợp lệ trong mô hình. Đặt tất cả trạng thái có đỉnh `exit` vào tập “còn hoàn thành được”. Duyệt cạnh ngược, thêm mọi trạng thái dẫn vào tập ấy. Những trạng thái còn lại là các trạng thái không có đường tới đích trong đồ thị đã duyệt.

Điều này khác với chỉ kiểm tra một node không có cạnh đi ra. Một vòng lặp kín vẫn có cạnh nhưng không thoát được. Nó cũng khác với chứng minh người chơi sẽ tự chọn đường thoát: người chơi vẫn có thể thử sai van hoặc thăm lại một nơi bao lâu họ muốn.

Khi giới hạn `cap = 2`, chương trình đã bỏ qua trạng thái mới. Kết quả đúng là `complete:false`; chưa thấy đích thì `canWin:null`, không phải false; không tính danh sách stranded từ đồ thị thiếu. Nếu đích đã được tìm thấy trước lúc chạm cap, có thể công bố một witness cụ thể, nhưng vẫn không được kết luận tất cả trạng thái đều phục hồi được.

Fixture chỉ có 8 đỉnh và 64 tổ hợp bit, nên giới hạn mặc định 512 đủ làm chặn trên thô. Chỉ 25 trạng thái thực sự có thể tới. Trong dự án lớn, một mô hình thêm số lượng vật phẩm, đối tượng động và lịch sử lựa chọn có thể tăng rất nhanh; cần mô hình hóa có chủ đích, chia contract và giữ kết quả UNKNOWN trung thực.

### 7.4. Ba lỗi được đưa vào có chủ đích

**Khóa cuối đòi huy hiệu:** Đồ thị đầy đủ vẫn có đường kết thúc và không có softlock vì có thể quay lại thi. Nhưng khi bỏ mọi cạnh cuộc thi, không có đường hoàn thành. Đó là vi phạm hợp đồng “cuộc thi tùy chọn”, không nhất thiết là softlock của đồ thị đầy đủ.

**Nhật ký không có đường về:** Một đường chính vẫn kết thúc được, nhưng hai trạng thái `archive:1` và `archive:3` không thể ra. Chúng khác nhau vì người chơi có thể ghé trước hoặc sau khi đã khảo sát và quay lại. Đếm vị trí thay vì vị trí×sự thật sẽ che mất khác biệt trạng thái này.

**Không có bản tóm tắt:** Vẫn xem bản dài để đi tiếp được. Nhưng người chọn không dùng đoạn dài không có đường. Đây là lỗi thiết kế của chính phương án được hứa, dù không phải mọi trò chơi đều bắt buộc cho phép bỏ mọi nội dung dài. Trong ca mẫu, đó là một hợp đồng đã công bố nên phải được kiểm tra.

### 7.5. Điều các kiểm tra không làm

Chúng không kiểm tra:

- Người chơi có thấy ngã rẽ, đọc được sơ đồ hoặc nhận ra vật tương tác.
- Câu đố trong engine có lời giải và bộ điều khiển thật phát đúng kết quả.
- Tiến độ câu đố có được giữ nguyên khi mở và đóng bảng chuyện.
- Camera, focus, nhạc và âm thanh đã trả về đúng chủ sở hữu.
- Một bản tóm tắt bằng ngôn ngữ khác có giữ đầy đủ thông tin.
- Asset tải lỗi, frame rate thấp, thiết bị đổi hay quá trình bị đóng.
- Bản lưu trên đĩa, quy trình migration hay engine phục hồi scene.
- Chất lượng câu chuyện, cảm giác công bằng hoặc hiệu quả của tùy chọn hỗ trợ.

Các con số 25, 17 và 2.539 thuộc fixture và chương trình, không phải điểm chất lượng trải nghiệm.

## 8. Từ đồ thị trừu tượng tới nguyên mẫu engine

### 8.1. Phân lớp trách nhiệm

Một cách chia nhỏ:

| Lớp | Đọc | Được quyết định | Không nên tự làm |
|---|---|---|---|
| Điều khiển nhân vật/khám phá | Input đã remap, vị trí và tương tác | Yêu cầu khảo sát, tương tác đúng đối tượng | Tự mở khóa đoạn cuối vì chạm trigger hiển thị |
| Miền câu đố | Cấu hình van, hành động và điều kiện | Xác nhận WATER khi lời giải hợp lệ | Tự điều khiển toàn bộ UI, nhạc và lưu |
| Tiến trình khu | Sự thật đã xác nhận | Cạnh chuyển, milestone và snapshot | Suy “đã hiểu” từ thời gian xem text |
| Lớp chuyện | Snapshot đã xác nhận, lựa chọn hợp lệ | Chọn nội dung/nhánh trình bày | Cấp thưởng lặp vì phát lại lời thoại |
| Lớp trình bày | Snapshot, yêu cầu hợp lệ và token | Render, âm thanh, focus/camera theo lease | Làm nguồn chân lý riêng của tiến trình |
| Backend checkpoint | Snapshot DTO theo hợp đồng | Lưu/khôi phục theo xác nhận rõ ràng | Hứa bền vững chỉ vì serialize thành công |

Có thể gộp vài lớp khi nguyên mẫu rất nhỏ. Điều quan trọng là **không có hai chủ sở hữu mâu thuẫn cho một sự thật**. Một scene câu đố không cần biết đường dẫn node của bảng kết quả; nó có thể phát sự kiện miền, để cấp trên quyết định phản ứng.

Godot khuyến nghị scene tập trung, hạn chế phụ thuộc ngầm và để ngữ cảnh cấp trên kết nối hoặc cung cấp phụ thuộc. Tài liệu signals mô tả cơ chế phản ứng giữa các node. Hai hướng dẫn hỗ trợ cách chia trách nhiệm này, không tự cung cấp giao dịch phần thưởng hay chống callback cũ cho dự án của bạn. [Godot 4.5 — Scene organization](https://docs.godotengine.org/en/4.5/tutorials/best_practices/scene_organization.html), [Using signals](https://docs.godotengine.org/en/4.5/getting_started/step_by_step/signals.html)

### 8.2. Không dùng pause thay cho kiểm tra quyền

Khi mở một bảng chuyện, xác định riêng:

- Vật lý và AI có tạm dừng không?
- UI và narration có cần tiếp tục?
- Nhạc có được giữ hoặc chuyển trạng thái không?
- Input thoát bảng được xử lý ở đâu?
- Khi quay lại, trạng thái giữ nút cũ được xóa hay đòi nhả nút?
- Callback của một scene đã bỏ có còn hiệu lực không?

Trong Godot 4.5, pause và process mode ảnh hưởng việc xử lý node; tín hiệu vẫn có thể gọi hàm dù script không còn được xử lý bình thường. Vì vậy, “đã pause gameplay” không chứng minh mọi callback đều bị chặn. Cần kiểm tra epoch/ownership ở nơi công bố kết quả. [Godot — Pausing games and process mode](https://docs.godotengine.org/en/4.5/tutorials/scripting/pausing_games.html)

Không sao chép chính sách pause từ chơi đơn sang phiên nhiều người mà không xác định chủ sở hữu đồng hồ. Bài này chỉ thiết kế trải nghiệm chơi đơn; một overlay cục bộ trong trò chơi dùng chung không có nghĩa thế giới chung phải dừng.

### 8.3. Timeline là phương tiện trình bày, không phải bằng chứng duy nhất của tiến trình

Một marker có thể phát nhạc, đổi hình hoặc gọi một phản ứng. Nếu người chơi tua qua, bỏ cảnh, tải lại hoặc cảnh được phát lại, các marker và callback phải được xử lý theo chính sách đã định.

Trong workflow Timeline của Unity, Signal Emitter, Signal Asset và Signal Receiver nối marker với phản ứng. Khi áp dụng vào câu chuyện, dùng chúng cho hợp đồng trình bày phù hợp; đừng mặc định mỗi lần phát marker là một giao dịch gameplay mới. [Unity Timeline 1.8 — Markers and signals](https://docs.unity3d.com/Packages/com.unity.timeline@1.8/manual/wf-signals.html)

Một bản dựng cần thử ít nhất bốn đường:

1. Xem trọn lần đầu.
2. Bỏ qua ngay từ đầu.
3. Hủy hoặc đổi scene giữa chừng.
4. Tải lại milestone đã hoàn thành rồi mở lại nội dung.

Ở mọi đường, sự thật thế giới phải nhất quán với hành động đã xác nhận. Sự khác nhau hợp lệ nằm ở độ sâu trình bày hoặc một quyết định đã được thiết kế rõ, không ở việc callback may mắn chạy bao nhiêu lần.

### 8.4. Hỗ trợ theo từng loại hoạt động

Đừng để một thanh “độ khó” duy nhất che đi các yêu cầu rất khác nhau. Người muốn câu đố khó hơn có thể vẫn cần ít thao tác lặp hơn. Người thích đọc chuyện có thể không muốn thử thách thời gian. Tùy chọn hỗ trợ và việc không đọc bản dài cũng không phải dấu hiệu người chơi thiếu quan tâm.

Có thể cung cấp:

- Gợi ý câu đố theo mức, do người chơi gọi.
- Nhắc mục tiêu và nhật ký có thể mở lại.
- Chọn tham gia cuộc thi, hoặc bỏ đi mà không mất tiến trình chính.
- Thời hạn tùy chỉnh hoặc không có thời hạn cho nhánh thích hợp.
- Đầu vào thay thế và tùy chọn giữ/bật tắt thao tác lặp.
- Tóm tắt chuyện, phụ đề và nhịp văn bản do người dùng điều khiển.

Xbox XAG 108 thảo luận các tùy chọn theo cơ chế và nhãn tôn trọng người chơi; XAG 116 đề cập giới hạn thời gian của tương tác UI ngoài cơ chế chơi cốt lõi. Dùng chúng như checklist thiết kế để kiểm tra theo ngữ cảnh, không như chứng nhận rằng fixture đã tiếp cận được cho mọi người. [XAG 108 — Difficulty options](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-108-difficulty-options), [XAG 116 — Time limits](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-116-time-limits)

## 9. Kiểm tra nhịp thực tế mà không suy quá dữ liệu

### 9.1. Một câu hỏi trước một đợt thử

Không thử cùng lúc câu hỏi “nhật ký có hay không”, “cuộc thi có vui không”, “câu đố có quá khó không” bằng một chỉ số hoàn thành chung.

Ví dụ câu hỏi hẹp:

> Người chơi có nhận ra họ được rời khu mà không tham gia cuộc thi không?

Bản thử cần có lựa chọn rõ, đường kết thúc thật hoạt động và một nhiệm vụ không ép họ thi. Nếu người điều phối nói “hãy thử tất cả mọi thứ”, kết quả không trả lời được câu hỏi về lựa chọn tự nhiên.

Một câu hỏi khác:

> Bản tóm tắt có cung cấp đủ ngữ cảnh cho hành động tiếp theo không?

Cần thử riêng tác vụ người chơi thực hiện được và lời giải thích của họ. Không dùng số giây mở bảng làm bằng chứng đọc hiểu. Không buộc ai đọc nhanh hơn hoặc tiếp tục khi họ muốn dừng.

### 9.2. Ghi dấu mốc đúng tầng

Có thể ghi các sự kiện nội bộ sau, sau khi được phép thu dữ liệu phù hợp:

- Bắt đầu và kết thúc phiên tác vụ.
- Yêu cầu một hoạt động.
- Miền xác nhận kết quả.
- Lớp trình bày xác nhận sẵn sàng.
- Người chơi hủy, thử lại, chọn hỗ trợ hoặc rời tác vụ.
- Mất focus/thiết bị, lỗi tải hoặc hết thời gian quan sát.

Giữ riêng thời gian **đang có cơ hội thực hiện tác vụ**, thời gian đọc tự chọn và thời gian lỗi kỹ thuật. Định nghĩa đồng hồ và chính sách pause trước. Nếu thiếu xác nhận trình bày thì đánh dấu chưa có bằng chứng, không điền bằng thời điểm request.

Không cần thu mọi phím gõ, ghi âm hoặc thông tin nhạy cảm để kiểm tra một câu hỏi về thứ tự hoạt động. Dữ liệu hư cấu trong bài không phải mẫu đồng thuận hoặc cơ sở pháp lý để thu dữ liệu người thật.

### 9.3. Ba cách đọc cùng một kết quả

Giả sử trong một thử nghiệm giả định, nhiều người rời cuộc thi ngay khi vào. Có ít nhất ba giả thuyết:

- Họ không hứng thú với nhánh thao tác và việc rời là quyền lựa chọn đang hoạt động tốt.
- Họ không hiểu quy tắc hoặc cách điều khiển.
- Họ tưởng cuộc thi bắt buộc, vào thử rồi tìm đường quay lại.

Cùng một log “leaveContest” không phân biệt được ba điều đó. Cần quan sát tình huống, câu hỏi tự nguyện không dẫn dắt, trạng thái UI, thiết bị và điều kiện thử. Sau khi chọn một giả thuyết có bằng chứng, thay một phần liên quan rồi thử lại.

Nếu người chơi quay lại câu đố nhiều lần, cũng không tự kết luận họ thích khám phá. Có thể bản đồ không rõ hoặc trạng thái van bị reset sai.

### 9.4. Ma trận thử nguyên mẫu

| Trục | Ca cần thử | Kết quả logic tối thiểu | Bằng chứng ngoài mô hình |
|---|---|---|---|
| Trình bày chuyện | Dài, tóm tắt, xem lại | Cùng sự thật bắt buộc nếu không có quyết định mới | Text có đủ thông tin, focus và âm thanh đúng |
| Nhánh phụ | Không vào, vào rồi quay lại | Không mất quyền hoàn thành chính | Người chơi nhận ra nhánh và đường về |
| Câu đố | Sai, đúng, rời rồi trở lại | Không grant sai; bảo toàn dữ kiện đã chọn giữ | Feedback giúp hiểu trạng thái |
| Cuộc thi | Bỏ qua, chưa đạt, thắng, rời | Không khóa cổng chính hoặc nhân huy hiệu | Quy tắc và tính tùy chọn có rõ không |
| Vòng đời | Tải checkpoint khi đang chờ | Bỏ callback cũ, trạng thái mới hợp lệ | Camera, input và tài nguyên thật được dọn |
| Hỗ trợ | Chữ lớn, input thay thế, không đoạn dài | Không bị loại khỏi luồng được hứa | Kiểm tra build và người chơi phù hợp |
| Nội dung | Thiếu asset hoặc bản dịch | Không có tiến trình giả do lỗi trình bày | Thông báo và fallback dùng được |

Một lần mô phỏng không chứng nhận toàn bộ hàng. Checklist tốt ghi rõ phần nào đã chạy và phần nào còn cần build/thiết bị/người tham gia.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có thể có | Cách kiểm tra và sửa cụ thể |
|---|---|---|
| Mọi phòng đều có đủ bốn hoạt động nhưng nhịp rời rạc | Dùng quota thể loại thay vì mục đích | Ghi việc riêng của từng đoạn; bỏ đoạn không đóng góp rồi thử lại một tác vụ |
| Lời thoại giải thích điều người chơi chưa thể làm | Nhánh chuyện chỉ dựa vị trí, không dựa sự thật | Chọn lời thoại theo snapshot; thêm ca quay lại sau khi hoàn thành |
| Nhánh “tùy chọn” không thể bỏ | Vật thưởng nằm trong guard bắt buộc | Duyệt graph với mọi cạnh nhánh bị loại; bỏ reward khỏi guard hoặc đổi lời hứa rõ ràng |
| Có đường thắng nhưng người chơi mắc ở nhật ký phụ | Chỉ kiểm tra start→exit | Duyệt mọi trạng thái reachable và reverse reachability; thêm đường quay lại |
| Đã xem hết cảnh nhưng câu đố chưa hoàn thành | Presentation tự đóng vai miền câu đố | Commit WATER từ logic câu đố; UI chỉ phản ánh snapshot |
| Bỏ cảnh làm cổng không mở | Quyền tiến trình phụ thuộc một marker không luôn chạy | Tách state commit khỏi hiệu ứng; định nghĩa skip đưa về trạng thái chính tương đương |
| Tải lại khiến huy hiệu được grant lần nữa | Callback cũ còn quyền | Vô hiệu ticket theo epoch; grant theo sự thật/mã kết quả duy nhất |
| Đóng bảng chuyện vô tình bắt đầu cuộc thi | Dùng cùng cạnh nhấn qua hai ngữ cảnh | Gắn input với context; yêu cầu neutral/release trước khi rearm trong adapter |
| Đang đọc mà bộ đếm ngoài màn vẫn kết thúc tác vụ | Đồng hồ/chính sách pause không rõ | Liệt kê clock domains; thử pause thật trong build, không chỉ dừng animation |
| Tóm tắt dài tương đương bản đầy đủ | Chỉ rút font, không chọn thông tin bắt buộc | Viết mục tiêu/kết quả/nghĩa hành động kế tiếp; kiểm tra riêng hiểu đúng |
| Câu đố lặp lại y hệt khi tải checkpoint | Chỉ lưu vị trí, quên sự thật và world state | Định nghĩa snapshot nhất quán; kiểm tra giữ/reset từng loại dữ kiện |
| Kiểm tra báo không có softlock sau khi chạm cap | Xem graph thiếu như graph hoàn chỉnh | Trả UNKNOWN, tăng budget hoặc giảm mô hình với giả định được công bố |
| Thời lượng ước lượng được báo thành số trung bình | Nhầm ngân sách tác giả với đo thực tế | Ghi rõ trace và khoảng thiết kế; tách khỏi dữ liệu đã quan sát |
| Tỷ lệ hoàn thành cao bị xem là câu chuyện hay | Dùng metric không đo đúng mục tiêu | Thêm câu hỏi và tác vụ liên quan; giữ kết luận trong phạm vi bằng chứng |

## Bài thực hành

Mỗi bài dưới đây độc lập. Bắt đầu từ `fixture()` gốc, không giữ đột biến của bài trước. Nếu thử mã, đặt kiểm tra ở cùng file sau các định nghĩa và trước phần in kết quả; tổng checks có thể khác bản chuẩn. Không cần engine hoặc dữ liệu người chơi.

### Bài 1 — Huy hiệu tùy chọn bị biến thành khóa

Trong một bản sao fixture, thay `requires` của cạnh `finish` bằng `BASE | F.BADGE`.

Yêu cầu:

1. Tính mặt nạ mới.
2. Nêu kết quả của audit đầy đủ và audit `{noContest:true}` đối với `canWin`.
3. Giải thích vì sao một audit không có stranded vẫn chưa đủ giữ lời hứa “cuộc thi tùy chọn”.
4. Sửa đúng một trường để trả lại hợp đồng ban đầu.

### Bài 2 — Bỏ đoạn dài có còn đường chơi?

Tạo fixture mới và chỉ loại hai cạnh `briefSummary`, `reportSummary`; giữ `archiveReturn`. Không sửa cờ hay các cạnh khác.

Yêu cầu:

1. So sánh `audit()` với `audit({noLongText:true})`.
2. Vì sao chỉ phục hồi `briefSummary` vẫn chưa đủ?
3. Nêu hai lớp kiểm tra riêng cho “có cạnh tóm tắt” và “bản tóm tắt thật đủ thông tin”.

### Bài 3 — Nhánh nhật ký mất lối về

Bỏ cạnh `archiveReturn` khỏi fixture mới.

Yêu cầu:

1. Nêu hai khóa trạng thái stranded được chương trình tìm thấy.
2. Viết một trace từ khởi đầu tới mỗi trạng thái ấy.
3. Vì sao “màn vẫn có đường thắng” không bác bỏ lỗi?
4. Sửa dữ liệu tối thiểu, không xóa nhật ký và không teleport tự động.

### Bài 4 — Cộng thời gian cho đúng trace

Dùng đường mở rộng trong chương trình nhưng đổi từ một lần `wrongValve` thành **ba lần** liên tiếp trước `solveValves`. Các khoảng khác giữ nguyên; mỗi `wrongValve` có khoảng [3,5] giây.

Yêu cầu:

1. Tính khoảng mới.
2. Trạng thái cuối có đổi không?
3. Có được kết luận đường mở rộng “làm chậm người chơi trung bình” một con số cố định không? Giải thích.
4. Nếu cho phép thử sai không giới hạn, có một chặn trên thời lượng chung từ fixture không?

### Bài 5 — Callback giải đố sau khi tải lại

Tạo coordinator mới. Hoàn thành đúng một lần `briefSummary`, rồi `survey`. Gọi `begin("solveValves")` và giữ ticket T nhưng chưa complete.

Sau đó gọi:

`restore({node:"valves", facts:3})`

Rồi gọi `complete(T)`.

Yêu cầu:

1. Nêu node, facts, epoch, revision và pending sau restore và callback cũ.
2. Bắt đầu lại `solveValves`, complete ticket mới; nêu node/facts/revision.
3. Complete lần hai ticket mới có làm gì không?
4. Nếu chỉ so tên hành động mà không kiểm tra ticket/context, lỗi nào có thể xảy ra?

### Bài 6 — Thêm phương án câu đố có hỗ trợ

Trong fixture mới, chép cạnh `solveValves` thành cạnh mới:

- id: `solveValvesAssist`.
- Nguồn/đích, requires, grants, activity và presentation giữ nguyên.
- Khoảng biên tập: [20,70] giây.

Đường thử: `briefSummary → survey → solveValvesAssist → reportSummary → finish`.

Yêu cầu:

1. Tính node/facts cuối và khoảng biên tập.
2. Số trạng thái reachable trong graph có tăng không? Giải thích theo định nghĩa khóa.
3. Kiểm tra phương án này không đòi BADGE hoặc đoạn chuyện dài.
4. Nêu hai điều cần thử ngoài mô hình trước khi khẳng định tùy chọn hỗ trợ dùng được.

<details>
<summary>Đáp án và cách tự đối chiếu sáu bài</summary>

**Bài 1.** Mặt nạ là 15 OR 32 = **47**. Audit đầy đủ có `canWin:true`; người chơi có thể thi lấy BADGE rồi kết thúc. Audit không cuộc thi có `canWin:false`. Không có stranded chỉ nói có một cách đi tiếp từ mỗi trạng thái, không nói cách đó tôn trọng lựa chọn bỏ cuộc thi. Sửa `finish.requires` về `BASE` (15). Không cần sửa badge thành phần thưởng tự cấp cho tất cả, vì lỗi nằm ở guard.

**Bài 2.** Graph đầy đủ vẫn có đường qua hai bản dài, nên canWin true. Khi loại cạnh presentation `long`, ở brief không còn cạnh ra nên canWin false. Chỉ thêm lại tóm tắt đầu sẽ cho tới rest, nhưng vẫn không có cạnh tới garden nếu không dùng reportLong. Cần phục hồi cả hai phương án tóm tắt hoặc một thiết kế thay thế được công bố tương đương. Test graph chứng minh cạnh và sự thật; test build kiểm tra text/đọc lại/focus/ngôn ngữ; một tác vụ hoặc trao đổi tự nguyện có thể cung cấp bằng chứng hiểu thông tin, không suy từ callback.

**Bài 3.** Hai trạng thái: **archive:1** và **archive:3**.

- `briefSummary → visitArchive` tới archive:1.
- `briefSummary → survey → backToFork → visitArchive` tới archive:3.

Một trace khác có thể đi thẳng đường chính và tới exit, nhưng người chọn nhánh nhật ký bị mắc. Phục hồi cạnh archiveReturn từ archive về fork, requires BRIEF, grant LORE và khoảng [20,60]. Hành động quay về phải còn truy cập được trong UI/build, không chỉ tồn tại trong graph.

**Bài 4.** Đường gốc đã gồm một lần thử sai và có [159,372]. Thêm hai lần nữa cộng [6,10], được **[165,382] giây**. Trạng thái vẫn **exit:63** vì thử sai không grant/xóa cờ. Không suy số trung bình từ một trace và khoảng tác giả. Nếu số lần thử không bị giới hạn, fixture không cung cấp chặn trên chung cho thời lượng mọi trace. Điều này không mâu thuẫn với mọi trạng thái có đường kết thúc.

**Bài 5.** Hai complete đầu tạo revision 2 và trạng thái valves:3. Restore hợp lệ tăng epoch từ 1 lên **2**, revision lên **3**, pending thành **null**. Complete T trả STALE và không đổi những giá trị đó. Ticket giải mới complete thành **rest:7**, revision **4**, epoch vẫn 2; complete thêm lần nữa trả STALE, không tăng revision hoặc cờ. Nếu chỉ so tên, callback cùng tên từ vòng đời cũ có thể hoàn thành hộ một hoạt động mới chưa diễn ra. Code mẫu còn kiểm tra đúng tham chiếu ticket đang giữ; nó không phải giao thức xác thực ngoài tiến trình.

**Bài 6.** Trạng thái cuối **exit:15**. Khoảng là [5+25+20+5+4, 10+60+70+12+8] = **[59,160] giây**. Không tăng số trạng thái reachable: cạnh mới đi từ cùng trạng thái nguồn tới đúng cùng trạng thái đích; khác tên hành động/thời lượng không nằm trong khóa `node:facts`. Bản đầy đủ vẫn 25 trạng thái. Audit noContest+noLongText vẫn có đường; trace hỗ trợ không dùng cạnh contest hoặc long. Ngoài mô hình, cần kiểm tra input thực/feedback/phương án hủy, nội dung hỗ trợ có rõ và có thể chọn lại hay không, và thử với người chơi phù hợp khi có đồng thuận. Khoảng ngắn hơn trong dữ liệu không chứng minh hỗ trợ thật tiết kiệm thời gian hay làm ai hiểu hơn.

Ví dụ đột biến và kiểm tra cho bài 6, dùng riêng fixture mới:

```javascript
const assistedData = fixture();
const assisted = copy(
  assistedData.edges.find(e => e.id === "solveValves"));
assisted.id = "solveValvesAssist";
assisted.seconds = [20, 70];
assistedData.edges.push(assisted);
const assistedModel = compile(assistedData);
const assistedResult = assistedModel.run([
  "briefSummary", "survey", "solveValvesAssist",
  "reportSummary", "finish"
]);
equal(assistedResult.state, { node: "exit", facts: 15 });
equal(assistedResult.estimateSeconds, [59, 160]);
equal(assistedModel.audit().reached, 25);
ok(assistedModel.audit({
  noContest: true, noLongText: true
}).canWin);
```

</details>

## Câu hỏi tự kiểm tra

1. Một màn không có thử thách hành động có nhất thiết thiếu nội dung không?
2. Vì sao “MAP đã grant” không chứng minh người chơi đã hiểu sơ đồ?
3. Khác biệt giữa “có đường thắng”, “không có trạng thái mắc kẹt” và “có thể bỏ nhánh tùy chọn” là gì?
4. Vì sao bản tóm tắt có thể grant cùng REPORT với bản dài mà không đồng nghĩa người chơi đọc như nhau?
5. Tại sao dữ liệu thời lượng không tham gia audit khả năng hoàn thành trong ví dụ?
6. Nếu thay vật phẩm vĩnh viễn bằng chìa tiêu hao, phần nào của mô hình phải đổi?
7. Vì sao pause không thay thế được kiểm tra ticket trong callback?
8. Kết quả mô hình PASS có cho phép ghi “nhịp chơi tốt và tiếp cận được cho mọi người” không?

<details>
<summary>Gợi ý tự kiểm tra</summary>

1. **Không.** Chỉ thêm hoạt động nếu nó phục vụ lời hứa trải nghiệm và có quan hệ đáng giá với phần còn lại. Một trò chơi khám phá/giải đố có thể chủ động không có phần hành động.
2. MAP là một trạng thái cung cấp dữ kiện do adapter xác nhận. Thấy, đọc và hiểu cần bằng chứng khác; không gán trạng thái tâm trí bằng một flag kỹ thuật.
3. Câu đầu là tồn tại một trace từ start tới thắng. Câu hai đòi mọi trạng thái reachable đều còn trace tới thắng trong mô hình. Câu ba kiểm tra thêm dưới chính sách không dùng nhánh tùy chọn; nó có thể sai dù hai câu trước đúng.
4. REPORT biểu thị kết quả và quyền truy cập thông tin tối thiểu, không biểu thị số dòng đã đọc. Bản dài tăng chiều sâu tùy chọn, không âm thầm sở hữu tiến trình chung.
5. Chúng là khoảng thiết kế cho trace. Fixture không có timer, tài nguyên giảm theo thời gian hay cửa đóng sau deadline; đưa chúng vào audit sẽ tạo ra quy tắc không có.
6. Phải thêm số lượng/tập vật phẩm còn lại và trạng thái cửa đã mở, thay phép OR đơn điệu bằng chuyển trạng thái tiêu hao đúng, rồi duyệt lại tổ hợp trạng thái. Checkpoint phải giữ những thành phần nhất quán đó.
7. Callback vẫn có thể tới từ hoạt động/scene cũ; cơ chế pause của engine cũng không đồng nghĩa mọi sự kiện ngừng chạy. Quyền commit cần kiểm tra tại nơi thay đổi tiến trình.
8. **Không.** Nó kiểm tra contract khai báo của graph và coordinator. Cần kiểm tra engine, trình bày, điều khiển, hỗ trợ và trải nghiệm người chơi phù hợp; mọi kết luận phải ghi đúng bằng chứng thực có.

</details>

## Checklist trước khi xuất bản

- [ ] Tôi có một câu mô tả trải nghiệm làm trục chính, không chỉ danh sách thể loại.
- [ ] Mỗi hoạt động giải quyết một câu hỏi riêng và dùng lại kiến thức/động từ khi hợp lý.
- [ ] Dữ kiện bắt buộc không bị giấu trong một nhánh được gọi là tùy chọn.
- [ ] Graph gồm các sự thật ảnh hưởng lựa chọn, không chỉ các phòng.
- [ ] Tôi kiểm tra riêng một đường thắng và mọi trạng thái reachable còn đường hoàn thành.
- [ ] Tôi đã thử loại nhánh tùy chọn và phương án trình bày dài theo đúng lời hứa của bản thiết kế.
- [ ] Câu đố/logic miền xác nhận tiến trình; camera, animation và UI không tự phát thưởng.
- [ ] Hoàn thành, thử sai, hủy và tải lại đều có trạng thái đích rõ ràng.
- [ ] Callback cũ, duplicate và ticket không còn quyền không thay đổi phiên mới.
- [ ] Input/focus/camera/nhạc có chủ sở hữu và đường trả quyền được thử trong build.
- [ ] Thời lượng dự kiến, thời gian đo và kết luận về cảm xúc/hiểu biết được tách riêng.
- [ ] UNKNOWN không bị biến thành PASS hoặc “không có đường” vì hết budget.
- [ ] Hỗ trợ theo cơ chế không bị trộn với phần thưởng hay nhãn đánh giá con người.
- [ ] Ghi nhận rõ các kiểm tra engine, font, thiết bị, âm thanh và người chơi chưa thực hiện.

## Tài liệu tham khảo

Các nguồn dưới đây đã được mở kiểm tra khi biên soạn. Chúng hỗ trợ khung lý luận hoặc API cụ thể, không xác nhận các số liệu, fixture Nhà kính nhỏ hay chất lượng trải nghiệm của chương trình. Khóa phiên bản engine/package trong dự án thật; đường master hoặc tài liệu trực tuyến có thể thay đổi.

1. [Hunicke, LeBlanc, Zubek — MDA: A Formal Approach to Game Design and Game Research](https://users.cs.northwestern.edu/~hunicke/MDA.pdf): khung phân biệt cơ chế, động lực vận hành và trải nghiệm; dùng để đặt câu hỏi về hệ quả tương tác, không như công thức pha thể loại.
2. [inkle — Writing with ink](https://github.com/inkle/ink/blob/master/Documentation/WritingWithInk.md): cấu trúc lựa chọn, nhánh/nối lại, biến và giao tiếp với runtime của truyện tương tác.
3. [Godot 4.5 — Scene organization](https://docs.godotengine.org/en/4.5/tutorials/best_practices/scene_organization.html): trách nhiệm scene, phụ thuộc và kết nối qua ngữ cảnh.
4. [Godot 4.5 — Using signals](https://docs.godotengine.org/en/4.5/getting_started/step_by_step/signals.html): cơ chế sự kiện node và phản ứng; không tự mang ngữ nghĩa giao dịch của ứng dụng.
5. [Godot 4.5 — Pausing games and process mode](https://docs.godotengine.org/en/4.5/tutorials/scripting/pausing_games.html): phạm vi pause, process mode và hành vi tín hiệu cần xét khi mở hoạt động phụ.
6. [Unity Timeline 1.8 — Use markers and signals for footsteps](https://docs.unity3d.com/Packages/com.unity.timeline@1.8/manual/wf-signals.html): ví dụ chính thức về emitter/asset/receiver; tham khảo phương tiện nối timeline với phản ứng trình bày, không sao chép chủ đề ví dụ làm phần bắt buộc.
7. [Xbox XAG 108 — Difficulty options](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-108-difficulty-options): kiểm tra tùy chọn độ khó theo cơ chế và cách trình bày lựa chọn.
8. [Xbox XAG 116 — Time limits](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-116-time-limits): xem xét thời hạn của tương tác UI ngoài cơ chế chơi cốt lõi và phương án hỗ trợ thích hợp.
