# Nhận diện khoảnh khắc giá trị và điểm gãy trong trải nghiệm

> **Trọng tâm bài học:** Nhận diện lúc người dùng đạt kết quả có ích và chỗ hành trình không còn dẫn đến kết quả đó, dựa trên cả lời kể lẫn dữ liệu hành vi. **Nguyên tắc cốt lõi:** Một thao tác hoàn tất chỉ là chỉ báo; phải kiểm chứng đúng người, đúng việc, đúng thời điểm và không đánh đổi an toàn để làm đẹp phễu.

## Mục tiêu học tập

- Phân biệt khoảnh khắc nhận ra giá trị, nhận giá trị đầu tiên, chỉ báo kích hoạt và thao tác hoàn tất bằng ví dụ cụ thể.
- Khoanh vùng một hành trình theo vai trò, mục tiêu, điểm bắt đầu, kết thúc và cửa sổ quan sát.
- Tính tỷ lệ qua từng chặng, tỷ lệ đạt giá trị toàn hành trình và diễn giải thời gian đến giá trị với đúng mẫu số.
- Đối chiếu dữ liệu hành vi với quan sát để tách điểm gãy trải nghiệm, lỗi đo lường và giả thuyết nguyên nhân.
- Thiết kế phát biểu điểm gãy, quy tắc nghiệm thu và kế hoạch kiểm chứng có chỉ số bảo vệ.

Một hành trình có thể chạy trơn tru về mặt giao diện nhưng vẫn không giúp người dùng đạt điều họ cần. Ngược lại, một bước mất thêm thời gian để xác nhận thông tin có thể bảo vệ họ khỏi sai sót. Vì vậy, khi đọc bản đồ hành trình, người làm quản lý sản phẩm cần tìm hai loại dấu mốc: **khi nào giá trị thật sự xuất hiện** và **ở đâu việc đạt giá trị bị đứt đoạn**.

Bài học này hướng dẫn cách nhận diện các dấu mốc ấy, kết hợp lời kể với dữ liệu hành vi, rồi chuyển phát hiện thành giả thuyết sản phẩm có thể kiểm chứng. Mục tiêu là ưu tiên thay đổi theo giá trị cho người dùng, thay vì chỉ làm tăng số lần nhấp hay số bước hoàn thành.

## 1. Hiểu đúng khoảnh khắc giá trị

### Giá trị xuất hiện trong hoàn cảnh cụ thể

Khoảnh khắc giá trị là thời điểm người dùng nhận được hoặc nhận ra một kết quả có ý nghĩa đối với việc họ đang muốn làm. Kết quả đó phải gắn với một nhu cầu cụ thể, không chỉ với chức năng mà sản phẩm cung cấp.

Ví dụ, đối với người điều phối công việc nhóm:

- “Tạo được dự án” chứng minh họ đã thao tác thành công.
- “Giao được một nhiệm vụ” chứng minh hệ thống đã ghi nhận phân công.
- “Đồng nghiệp xác nhận đã nhận đúng việc và người điều phối nhìn thấy xác nhận đó” có thể giúp họ bớt phải nhắn hỏi lại.
- “Cả nhóm phối hợp được qua nhiều chu kỳ công việc” mới cho thấy giá trị được duy trì.

Không nên mặc định bước thứ nhất hay thứ hai là lúc người dùng đã nhận giá trị cốt lõi. Tùy nhu cầu, một thao tác đơn giản như lưu được ghi chú để đọc khi mất mạng cũng có thể là giá trị thực sự. Điều quyết định là kết quả người dùng cần, không phải độ phức tạp của tính năng.

Một cách viết giả thuyết giá trị:

> Với **[nhóm người dùng trong hoàn cảnh cụ thể]**, khi **[kết quả quan sát được]** xảy ra, họ có thể **[tiến bộ so với trước]**. Ta sẽ kiểm chứng bằng **[hành vi, kết quả và lời giải thích của người dùng]**.

Ví dụ:

> Với trưởng nhóm đang chia việc cho một đợt triển khai nhỏ, khi đồng nghiệp xác nhận nhiệm vụ và hạn hoàn thành, đồng thời trưởng nhóm nhìn thấy xác nhận, trưởng nhóm có thể ngừng nhắn riêng để kiểm tra việc đã được nhận. Ta sẽ kiểm chứng bằng lịch sử xác nhận, việc trưởng nhóm có còn phải hỏi lại hay không và lời kể của cả hai phía.

### Phân biệt những dấu mốc dễ bị đánh đồng

| Dấu mốc | Điều có thể kết luận | Điều chưa thể kết luận |
|---|---|---|
| Hoàn tất một thao tác | Một bước của luồng đã chạy xong | Người dùng đã giải quyết được vấn đề |
| Hiểu sản phẩm có ích ở đâu | Người dùng nhận ra khả năng tạo giá trị, thường được gọi là khoảnh khắc “à, hiểu rồi” | Họ đã thật sự đạt kết quả đó |
| Nhận giá trị đầu tiên | Người dùng có một kết quả hữu ích ban đầu | Kết quả đó sẽ lặp lại hoặc đủ lớn để họ trả phí |
| Nhận giá trị lặp lại | Sản phẩm tiếp tục hỗ trợ công việc trong những dịp có nhu cầu | Sản phẩm là nguyên nhân duy nhất khiến họ quay lại |

Những dấu mốc này không nhất thiết xảy ra theo một thứ tự cố định. Một người có thể hoàn thành công việc trước rồi mới nhận ra sản phẩm đã tiết kiệm cho mình bao nhiêu thời gian. Một người khác hiểu lời hứa giá trị ngay trong bản giới thiệu nhưng chưa bao giờ thực hiện được.

**Sự kiện kích hoạt** là quy ước đo lường mà đội sản phẩm chọn để đại diện cho việc người dùng bắt đầu nhận giá trị. Nó là một chỉ báo cần kiểm chứng, không phải sự thật chỉ vì đã được đặt tên trong công cụ phân tích. Nếu “tạo dự án” không đi kèm cải thiện nào trong công việc của người dùng, việc gọi nó là kích hoạt không làm nó trở thành khoảnh khắc giá trị.

### Một hành trình có thể có nhiều người hưởng giá trị

Trong sản phẩm cộng tác hoặc dịch vụ nhiều bên, giá trị của các vai trò có thể khác nhau:

- Người giao việc muốn biết việc đã có người chịu trách nhiệm.
- Người nhận việc muốn biết mình cần làm gì, khi nào và có đủ thông tin hay không.
- Người quản lý muốn nhìn được rủi ro tiến độ mà không phải hỏi từng người.

Không lấy sự tiện lợi của người giao việc làm bằng chứng rằng người nhận việc cũng có trải nghiệm tốt. Một luồng tự động gửi hàng loạt thông báo có thể giúp người giao việc thao tác nhanh hơn nhưng khiến đồng nghiệp quá tải. Bản đồ hành trình cần cho thấy cả bên được lợi và bên phải chịu thêm công sức.

## 2. Hiểu đúng điểm gãy

Điểm gãy là chỗ hành trình không tiếp tục dẫn đến kết quả người dùng cần, hoặc chỉ tiếp tục được bằng một cách khắc phục quá tốn kém, rủi ro hay khó chấp nhận. Điểm gãy có thể nằm trong giao diện, giữa hai kênh, giữa hai vai trò, hoặc sau khi hệ thống đã báo “thành công”.

### Điểm gãy khác với ma sát

Ma sát là công sức, thời gian hoặc sự bất tiện khi làm một bước. Ma sát không phải lúc nào cũng có hại. Ví dụ, yêu cầu kiểm tra người nhận trước khi chia sẻ dữ liệu có thể ngăn gửi nhầm. Xóa bước này để tăng tỷ lệ hoàn thành sẽ làm trải nghiệm nhanh hơn nhưng kém an toàn hơn.

| Hiện tượng | Cách diễn giải cần xem xét |
|---|---|
| Người dùng mất nhiều thời gian đọc lựa chọn | Có thể là nội dung khó hiểu, cũng có thể họ đang cân nhắc một quyết định quan trọng |
| Người dùng rời luồng | Có thể là thất bại, trì hoãn có chủ đích, đã đạt mục tiêu ở kênh khác hoặc không còn nhu cầu |
| Người dùng hoàn tất luồng | Có thể đã thành công, cũng có thể làm sai mà chưa nhận ra |
| Người dùng gọi hỗ trợ rồi hoàn tất | Giá trị có thể đạt được nhờ nhân viên cứu tình huống, chưa chắc luồng tự phục vụ hoạt động tốt |
| Người dùng quay lại nhiều lần | Có thể có giá trị lặp lại, cũng có thể họ phải thử lại vì tác vụ chưa xong |

Một tỷ lệ rời bỏ cao là **tín hiệu để điều tra**, chưa phải kết luận về điểm gãy hay nguyên nhân của nó.

### Ba dạng đứt đoạn cần nhận ra

1. **Không thể tiếp tục:** liên kết lỗi, không có quyền, dữ liệu không lưu hoặc không có lựa chọn phù hợp.
2. **Có thể tiếp tục nhưng không biết cách:** nhãn không rõ, phản hồi mơ hồ, không hiểu bước tiếp theo hoặc không biết phải chờ ai.
3. **Luồng tiếp tục nhưng giá trị bị mất:** giao việc nhầm người, xác nhận chỉ hiện cho một bên, thông tin không đến nơi, hoặc kết quả không dùng được trong công việc thực tế.

Dạng thứ ba dễ bị bỏ qua vì số liệu thao tác có thể vẫn đẹp. Ví dụ, hệ thống ghi nhận đã gửi lời mời, nhưng người nhận không truy cập được nhiệm vụ. Người giao việc tưởng đã phân công xong; người nhận chưa biết có việc; cả hai chỉ phát hiện khi gần đến hạn.

## 3. Đặt ranh giới hành trình trước khi tìm vấn đề

Muốn tìm đúng khoảnh khắc giá trị và điểm gãy, cần thống nhất đang quan sát hành trình nào. Không dùng một sơ đồ chung cho mọi người dùng, mọi mục tiêu và mọi thời điểm.

### Mô tả một hành trình đủ rõ

Trước khi phân tích, ghi lại:

- **Chủ thể:** ai có nhu cầu; ai khác tham gia; mỗi người có quyền hạn gì.
- **Bối cảnh:** họ đang làm gì, vì sao cần làm lúc này và dùng thiết bị hoặc kênh nào.
- **Điểm bắt đầu:** sự kiện thể hiện nhu cầu hoặc lúc họ bắt đầu thực hiện công việc.
- **Kết quả cần đạt:** điều gì thay đổi trong đời sống hoặc công việc của họ.
- **Điểm kết thúc:** quan sát đến khi nào để biết kết quả đã đạt, thất bại hay còn chờ.
- **Phương án thay thế:** nếu không dùng sản phẩm, họ sẽ làm bằng cách nào.
- **Các nhánh quan trọng:** người mới và người cũ; có và chưa có tài khoản; quyền truy cập khác nhau; tự phục vụ và có hỗ trợ.

Ví dụ, “hành trình dùng phần mềm quản lý công việc” quá rộng. “Trưởng nhóm mới phân công nhiệm vụ thật đầu tiên cho một đồng nghiệp chưa có tài khoản” cụ thể hơn và bộc lộ được điểm bàn giao giữa hai người.

### Vẽ theo kết quả, không chỉ theo màn hình

```mermaid
flowchart TD
    A["Nhu cầu chia việc"] --> B["Tạo nơi chứa công việc"]
    B --> C["Giao nhiệm vụ đúng người, đủ thông tin"]
    C --> D{"Người nhận có quyền xem?"}
    D -->|Có| E["Đúng người nhận xem đúng nhiệm vụ"]
    D -->|Không| F["Điểm gãy: chưa bàn giao được nhiệm vụ"]
    F --> G["Giải thích lỗi và hướng dẫn chuyển tài khoản"]
    G --> D
    E --> H["Người nhận chủ động xác nhận"]
    H --> I["Người giao xem xác nhận tương ứng"]
    I --> J["Kiểm chứng: có bớt hỏi lại để biết đã nhận?"]
    J --> K["Theo dõi giá trị lặp lại khi phối hợp thực hiện"]
```

Nhánh khôi phục không tự cấp thêm quyền. Người không có tài khoản được cấp quyền phải tìm trợ giúp phù hợp; vòng quay lại bước kiểm tra quyền chỉ xảy ra khi họ đã đổi tài khoản hoặc điều kiện truy cập đã được xử lý hợp lệ.

Ở mỗi chặng, đặt bốn câu hỏi:

1. Người dùng đang cố đạt điều gì?
2. Họ cần điều kiện nào để làm được?
3. Họ dựa vào dấu hiệu nào để biết mình đã thành công?
4. Nếu bước này hỏng, họ phát hiện và khôi phục bằng cách nào?

Giữ cả các điểm chạm ngoài sản phẩm như email, trao đổi trực tiếp và công cụ cũ. Nếu chỉ vẽ màn hình trong ứng dụng, đội sản phẩm có thể không thấy việc người dùng vẫn phải gọi điện xác nhận sau mỗi lần hệ thống báo hoàn thành.

## 4. Kết hợp bằng chứng để nhận diện khoảnh khắc giá trị

### Bắt đầu từ câu chuyện công việc đã xảy ra

Khi phỏng vấn, ưu tiên một lần sử dụng gần đây và cụ thể. Câu hỏi về hành vi đã diễn ra giúp tránh việc người dùng chỉ đánh giá ý tưởng theo phép lịch sự.

Một chuỗi câu hỏi có thể dùng:

- “Lần gần nhất bạn cần chia việc cho nhóm là khi nào? Chuyện gì khiến bạn bắt đầu?”
- “Bạn làm gì trước, rồi sau đó ai làm gì?”
- “Lúc nào bạn biết đồng nghiệp đã thực sự nhận việc?”
- “Sau dấu hiệu đó, bạn còn phải làm gì để yên tâm?”
- “Có bước nào bạn phải chuyển sang email, tin nhắn hoặc hỏi người khác không?”
- “Nếu không có công cụ này, lần đó bạn sẽ làm thế nào?”

Tránh hỏi dẫn dắt như “Bạn thấy tính năng xác nhận giúp tiết kiệm thời gian đúng không?”. Nếu người dùng trả lời có, vẫn chưa biết họ có bớt công việc thật hay chỉ thích cách diễn đạt.

Khi quan sát, ghi riêng ba lớp:

| Lớp ghi chép | Ví dụ |
|---|---|
| Quan sát | Người giao mở lại nhiệm vụ ba lần rồi nhắn riêng cho đồng nghiệp |
| Lời giải thích của người dùng | “Tôi không biết bạn ấy đã nhìn thấy chưa” |
| Diễn giải cần kiểm chứng | Trạng thái hiện tại chưa đủ giúp người giao yên tâm dừng kiểm tra |

Không viết lớp diễn giải thành sự thật. Người đó có thể kiểm tra vì nhiệm vụ đặc biệt quan trọng, dù trạng thái hệ thống đã rất rõ.

### Dùng dữ liệu hành vi để tìm phạm vi và vị trí

Dữ liệu hành vi trả lời những câu hỏi như: vấn đề xảy ra với ai, ở bước nào, tần suất bao nhiêu, có liên quan đến thiết bị, vai trò hay nhánh hành trình không.

Một bộ sự kiện phục vụ câu hỏi “hai bên đã phối hợp được chưa?” có thể gồm:

| Sự kiện | Ý nghĩa cần thống nhất |
|---|---|
| `project_creation_started` | Người giao bắt đầu tạo dự án cho một công việc thật |
| `project_created` | Dự án được lưu thành công |
| `task_assigned` | Nhiệm vụ hợp lệ được gán cho một đồng nghiệp khác |
| `recipient_task_viewed` | Đúng người nhận truy cập được đúng nhiệm vụ đã giao |
| `task_acknowledged` | Người nhận chủ động xác nhận đã nhận nhiệm vụ |
| `acknowledgement_seen` | Người giao đã xem xác nhận tương ứng |

Đây là ví dụ thiết kế đo lường, không phải bộ sự kiện bắt buộc cho mọi sản phẩm. Cần thống nhất “hợp lệ”, “người nhận” và “đã xem” trước khi phân tích. Một trang được tải không chứng minh người dùng hiểu nội dung. Một sự kiện gửi từ thiết bị cũng có thể thiếu hoặc trùng do lỗi thu thập.

Với hành trình nhiều người, dùng mã hành trình, mã nhóm và mã nhiệm vụ để nối đúng các bước. Nếu người giao tạo nhiệm vụ A nhưng đồng nghiệp xem nhiệm vụ B, không được ghép chúng thành một lần hoàn thành thành công.

Chỉ thu thập dữ liệu cần thiết cho câu hỏi đã xác định. Ưu tiên mã định danh thay cho nội dung nhiệm vụ, không đưa mật khẩu hoặc nội dung riêng tư vào sự kiện. Nếu dùng bản ghi phiên hay phỏng vấn, cần có sự đồng ý phù hợp, che dữ liệu nhạy cảm và giới hạn người được truy cập.

### Kiểm chứng một chỉ báo giá trị

Để đánh giá “hai bên đã xác nhận việc” có phải chỉ báo tốt hay không, cần đối chiếu:

1. **Tính có nghĩa:** người dùng có coi kết quả đó là tiến bộ thật không?
2. **Tính đúng thời điểm:** kết quả đến trước thời hạn mà người dùng cần hay đã quá muộn?
3. **Tính đúng vai trò:** sự kiện có được thực hiện bởi đúng người, trên công việc thật không?
4. **Tính liên hệ với kết quả tiếp theo:** nhóm đạt dấu mốc có ít phải hỏi lại, phối hợp tốt hơn hoặc tiếp tục sử dụng trong dịp có nhu cầu không?
5. **Phản ví dụ:** có người đạt dấu mốc nhưng vẫn thất bại, hoặc chưa đạt dấu mốc mà đã giải quyết được việc bằng cách khác không?

Nếu nhóm đạt dấu mốc quay lại nhiều hơn, chỉ có thể nói hai hiện tượng có liên hệ trong dữ liệu quan sát. Nhóm này có thể vốn có nhu cầu mạnh hơn hoặc nhóm đông hơn. Chưa đủ căn cứ khẳng định ép mọi người bấm xác nhận sẽ làm tăng giá trị hay giữ chân.

## 5. Nhận diện điểm gãy có hệ thống

### Tìm khoảng cách giữa điều người dùng kỳ vọng và điều thực tế xảy ra

Với mỗi bước, lập một hàng phân tích:

| Thành phần | Câu hỏi |
|---|---|
| Kết quả kỳ vọng | Người dùng nghĩ điều gì sẽ xảy ra sau hành động này? |
| Kết quả thực tế | Điều gì đã xảy ra, dựa trên bằng chứng nào? |
| Hậu quả | Sai lệch đó ngăn giá trị, làm chậm, tạo việc làm lại hay gây mất tin tưởng ra sao? |
| Cách khắc phục hiện tại | Người dùng có tự cứu được không, phải nhờ ai và tốn gì? |
| Giả thuyết nguyên nhân | Cơ chế nào có thể tạo ra sai lệch? |
| Mức chắc chắn | Đã kiểm chứng, mới có dấu hiệu hay chưa đủ dữ liệu? |

Ví dụ: người giao kỳ vọng “gửi lời mời” đồng nghĩa đồng nghiệp có thể mở nhiệm vụ. Thực tế, đồng nghiệp mở liên kết nhưng bị yêu cầu đăng nhập bằng tài khoản không có quyền. Hậu quả là hai người quay về tin nhắn riêng. Điểm gãy nằm ở việc bàn giao quyền truy cập, không đơn thuần ở nút gửi lời mời.

### Kiểm tra các lớp nguyên nhân

Không dừng ở nhãn “người dùng không hiểu”. Cần xác định cái gì khiến họ không hiểu và bằng chứng nào ủng hộ nhận định đó.

| Lớp cần kiểm tra | Dấu hiệu minh họa | Câu hỏi điều tra |
|---|---|---|
| Kỳ vọng | Người dùng chờ một kết quả sản phẩm không cung cấp | Lời giới thiệu hoặc bước trước đã tạo lời hứa nào? |
| Khả năng tìm thấy | Không biết chỗ xem lời mời hoặc trạng thái | Thông tin có xuất hiện ở nơi họ đang tìm không? |
| Khả năng hiểu | Nhầm “đã gửi” với “đã nhận việc” | Nhãn và phản hồi có phân biệt các trạng thái không? |
| Khả năng thực hiện | Không đủ quyền, thiếu dữ liệu, lỗi kết nối | Điều kiện cần có được kiểm tra và giải thích sớm không? |
| Bàn giao | Người gửi xong nhưng người nhận không tiếp tục được | Danh tính, quyền và nội dung có được bảo toàn qua kênh không? |
| Khôi phục | Thất bại rồi phải nhập lại hoặc không biết hỏi ai | Có thể thử lại an toàn, giữ tiến độ và tìm trợ giúp không? |
| Kết quả sau thao tác | Hệ thống báo xong nhưng công việc thật vẫn dở | Kết quả có đến đúng người, đúng lúc và dùng được không? |

Một điểm gãy có thể có nhiều nguyên nhân. Chẳng hạn, tỷ lệ xem nhiệm vụ thấp có thể do email không đến, tiêu đề không rõ, người nhận nghỉ phép hoặc lời mời sai địa chỉ. Chỉ thiết kế lại màn hình đích sẽ không xử lý được mọi nguyên nhân đó.

### Phân biệt điểm gãy của trải nghiệm với lỗi đo lường

Trước khi coi một đoạn phễu là vấn đề sản phẩm, kiểm tra:

- Sự kiện có bị thiếu trên một nền tảng hoặc phiên bản không?
- Dữ liệu có nối đúng người, nhóm và nhiệm vụ không?
- Người dùng có hoàn thành trên thiết bị hoặc kênh khác không?
- Có đếm lặp một người vì họ thử lại nhiều lần không?
- Khoảng quan sát có đủ dài cho công việc này không?
- Bước sau có thật sự bắt buộc đối với tất cả những người ở bước trước không?

Nếu chưa phân biệt được “chưa hoàn tất” và “không đo được”, phải ghi rõ phần chưa biết. Một bản đồ hành trình có vùng chưa biết còn hữu ích hơn một bản đồ rất đẹp nhưng gán nguyên nhân sai.

## 6. Sản phẩm mẫu: lần phân công đầu tiên của một nhóm

### Bối cảnh và quy tắc đếm

Đây là tình huống giả định để minh họa cách phân tích, không phải số liệu thực tế hay chuẩn tham chiếu ngành.

Một sản phẩm giúp nhóm nhỏ chia và theo dõi công việc. Đội sản phẩm đang nghiên cứu hành trình của trưởng nhóm mới, từ lúc bắt đầu tạo dự án đến khi biết đồng nghiệp đã nhận nhiệm vụ đầu tiên.

Quy ước của lượt phân tích:

- Có 200 hành trình từ 200 nhóm, mỗi nhóm có một trưởng nhóm được theo dõi.
- Tất cả bắt đầu tạo dự án cho công việc thật; loại bản thử nội bộ và nhiệm vụ tự giao.
- Mỗi hành trình theo dõi nhiệm vụ hợp lệ đầu tiên giao cho một đồng nghiệp. Các bước sau phải liên quan đúng nhiệm vụ đó.
- Mỗi hành trình đều đã được quan sát đủ bảy ngày kể từ lúc bắt đầu. Chỉ tính sự kiện trong cửa sổ đó.
- Các hàng của phễu lồng nhau: muốn thuộc hàng sau phải đã đạt các điều kiện ở hàng trước.
- Người giao và người nhận có mã vai trò riêng, được nối bằng mã nhóm và mã nhiệm vụ.

Khoảnh khắc giá trị ban đầu được **giả thuyết** là: người nhận xác nhận nhiệm vụ, và người giao nhìn thấy xác nhận nên không cần hỏi lại chỉ để biết việc đã được nhận. Việc bấm xác nhận chưa chứng minh người nhận hiểu đầy đủ yêu cầu; phần đó cần kiểm tra bằng quan sát và trao đổi.

### Đọc phễu theo đúng mẫu số

| Chặng đạt được trong bảy ngày | Số hành trình | Tỷ lệ qua từ chặng liền trước | Chưa đến được chặng này từ chặng trước |
|---|---:|---:|---:|
| Bắt đầu tạo dự án | 200 | Không áp dụng | Không áp dụng |
| Tạo xong dự án | 160 | 80% | 40 |
| Giao nhiệm vụ hợp lệ đầu tiên | 120 | 75% | 40 |
| Đúng người nhận xem đúng nhiệm vụ | 90 | 75% | 30 |
| Người nhận xác nhận và người giao xem xác nhận | 60 | 66,7% | 30 |

Tỷ lệ đạt chỉ báo giá trị tính từ đầu hành trình:

```text
60 / 200 = 30%
```

Tỷ lệ qua một bước có dạng:

```text
Số hành trình đủ điều kiện đạt bước sau trong cửa sổ quan sát
----------------------------------------------------------------
Số hành trình đã đạt bước trước trong cùng tập phân tích
```

Không cộng tỷ lệ rời ở từng bước để suy ra tỷ lệ thất bại toàn hành trình vì các tỷ lệ đó dùng mẫu số khác nhau. Trong ví dụ, 200 − 60 = 140 hành trình chưa đạt chỉ báo trong bảy ngày. Con số này không có nghĩa 140 người đều thất bại vĩnh viễn hoặc đều ghét sản phẩm. Cần điều tra họ chưa đạt vì lý do nào.

Chặng cuối có tỷ lệ rời tương đối cao nhất, nhưng hai chặng đầu mỗi chặng mất 40 hành trình. Chưa thể chọn ưu tiên chỉ bằng tỷ lệ rời hay số lượng mất. Độ nặng của hậu quả, nguyên nhân, giá trị kỳ vọng và khả năng khắc phục đều quan trọng.

### Tách nhánh để tránh kết luận từ số trung bình

Trong 120 hành trình đã giao nhiệm vụ, giả sử đội ghi nhận hai nhánh:

| Nhánh lời mời | Đã giao nhiệm vụ | Người nhận xem được | Cả hai phía hoàn tất xác nhận | Hoàn tất xác nhận / đã giao |
|---|---:|---:|---:|---:|
| Cùng hệ thống tài khoản công việc | 80 | 72 | 56 | 70% |
| Mời qua địa chỉ cá nhân, khác hệ thống tài khoản | 40 | 18 | 4 | 10% |
| Tổng | 120 | 90 | 60 | 50% |

Số liệu cho thấy nhánh thứ hai đáng điều tra. Nó chưa chứng minh khác hệ thống tài khoản là nguyên nhân: hai nhóm có thể khác về mức quen thuộc, quy mô hoặc loại công việc.

Đội quan sát thêm sáu phiên của nhánh thứ hai và gặp bốn trường hợp người nhận mở liên kết bằng tài khoản không có quyền truy cập. Đây là bằng chứng về một cơ chế gây khó khăn trong các phiên đã quan sát, không phải cơ sở để kết luận bốn phần sáu của toàn bộ người dùng đều gặp lỗi đó. Mẫu nhỏ và cách tuyển người có thể làm lệch kết quả.

### Tạo phát biểu điểm gãy đủ để hành động

Một phát biểu còn mơ hồ:

> Người dùng bỏ ở bước lời mời. Cần giảm số màn hình.

Một phát biểu rõ hơn:

> Với người nhận lời mời qua địa chỉ cá nhân, có dấu hiệu việc mở liên kết bằng tài khoản khác tài khoản được cấp quyền ngăn họ xem nhiệm vụ. Trên 40 hành trình đã giao việc thuộc nhánh này, 18 người nhận xem được nhiệm vụ trong bảy ngày. Bốn trong sáu phiên quan sát gặp tình huống sai tài khoản. Người giao không thấy rõ trở ngại và thường phải chuyển sang nhắn riêng. Cần kiểm tra thêm mức phổ biến của nguyên nhân và khả năng hướng dẫn chuyển đúng tài khoản.

Phát biểu thứ hai nối được nhóm người dùng, bối cảnh, vị trí đứt đoạn, hậu quả, bằng chứng và phần chưa chắc chắn. Nó không khóa đội sản phẩm vào một giải pháp trước khi hiểu vấn đề.

### Đo thời gian đến giá trị mà không che người chưa đạt

Thời gian đến giá trị, thường gọi là *time to value*, cần có mốc bắt đầu và mốc kết thúc rõ ràng. Trong ví dụ, có thể đo từ `project_creation_started` đến `acknowledgement_seen`, với điều kiện sự xác nhận trước đó hợp lệ.

Giả sử trong 60 hành trình đã đạt chỉ báo, trung vị thời gian là 18 giờ và phân vị 90 là 70 giờ. Cách báo cáo đủ nghĩa là:

> Trong cửa sổ bảy ngày, 60/200 hành trình đạt chỉ báo giá trị. Trong 60 hành trình đó, trung vị thời gian đạt là 18 giờ và phân vị 90 là 70 giờ.

Không viết “người dùng nhận giá trị sau 18 giờ” cho cả 200 hành trình. Với 140 hành trình chưa đạt, chưa có thời điểm hoàn thành trong cửa sổ quan sát; không được gán thời gian bằng 0 hoặc loại họ khỏi câu chuyện.

Bảy ngày chỉ là cửa sổ đo minh họa. Nếu người dùng cần xác nhận trong ngày để kịp chia việc, đạt chỉ báo vào ngày thứ sáu có thể đã quá muộn. Đội cần chọn thêm tỷ lệ đạt trong khoảng thời gian phù hợp với nhu cầu, chẳng hạn 24 giờ, nhưng không suy ra tỷ lệ đó từ trung vị 18 giờ. Cần tính trực tiếp từ dữ liệu.

### Đầu ra hoàn chỉnh: quyết định và quy tắc nghiệm thu

Từ dữ kiện trên, đội lập bản quyết định sau để chuyển từ nhận diện vấn đề sang công việc có thể kiểm chứng. Các quy tắc là **đề xuất thiết kế của tình huống giả định**, chưa phải kết quả triển khai.

| Trường quyết định | Nội dung đã điền |
|---|---|
| Phát hiện ưu tiên nghiên cứu | Nhánh mời qua địa chỉ cá nhân có 18/40 hành trình xem được và 4/40 hoàn tất xác nhận hai phía; cơ chế sai tài khoản xuất hiện ở bốn trong sáu phiên quan sát |
| Giá trị cần phục hồi | Đúng người nhận truy cập được nhiệm vụ, chủ động xác nhận và người giao biết việc đã được nhận mà không cần nhắn hỏi lại chỉ vì thiếu trạng thái |
| Hành động trước mắt | Kiểm tra các trường hợp sai tài khoản, thành công và tự khôi phục; thử luồng hướng dẫn đổi tài khoản nhưng giữ nguyên nhiệm vụ đích |
| Chuẩn đo nền | 60/200 đạt chỉ báo trong bảy ngày; riêng nhánh khác hệ thống tài khoản là 4/40. Trung vị 18 giờ và phân vị 90 là 70 giờ chỉ áp dụng cho 60 hành trình đã đạt |
| Bằng chứng còn thiếu | Chưa biết bao nhiêu trong 22 hành trình chưa xem bị sai tài khoản; chưa có tỷ lệ đạt trong 24 giờ; chưa chứng minh quan hệ nhân quả |
| Trách nhiệm và điểm xem lại | PM phụ trách quyết định; người nghiên cứu kiểm tra cơ chế; người phân tích kiểm tra nối sự kiện; nhóm triển khai kiểm tra quyền. Xem lại sau một vòng quan sát đã thống nhất; nếu thử nghiệm tiếp thì chờ đủ cửa sổ bảy ngày của từng nhóm |

**Bộ tiêu chí nghiệm thu Given–When–Then** dùng chung cho thiết kế, phân tích và kiểm thử:

| Mã | Given: điều kiện có trước | When: hành động hoặc tình huống | Then: kết quả cần quan sát |
|---|---|---|---|
| AC1 | Nhiệm vụ T được giao hợp lệ cho người R, R đang dùng đúng tài khoản có quyền | R mở lời mời của T | R xem được T; sự kiện xem gắn đúng nhóm, T và vai trò R, không ghép với nhiệm vụ khác |
| AC2 | R mở lời mời bằng tài khoản không có quyền | Hệ thống kiểm tra truy cập | Không lộ nội dung nhiệm vụ; thông báo nêu cách đổi tài khoản hoặc tìm trợ giúp, không tự mở rộng quyền |
| AC3 | R vẫn giữ quyền hợp lệ với T và đã chuyển đúng tài khoản | R tiếp tục từ lời mời cũ còn hiệu lực | Luồng quay lại đúng T, không buộc người giao tạo nhiệm vụ mới và không phát sinh lời mời trùng |
| AC4 | R xem được T và chủ động xác nhận | Người giao xem xác nhận của R cho T trong cửa sổ bảy ngày | Tính một lần đạt chỉ báo cho hành trình đó; việc hiển thị trang đơn thuần không thay thế xác nhận chủ động |
| AC5 | Sự kiện bị gửi lặp, thiếu khóa nối hoặc đến sau cửa sổ quan sát theo thời điểm hành động đã quy ước | Tổng hợp báo cáo | Khử trùng sự kiện hợp lệ; ghi phần thiếu khóa là chưa đo được; không đưa hoàn tất ngoài cửa sổ vào tử số bảy ngày |
| AC6 | Lời mời đã hết hạn hoặc quyền của R đã bị thu hồi | R quay lại liên kết đã lưu | Không cho xem nội dung trái quyền; giải thích tình trạng, cho đường tìm trợ giúp và không gán là đã nhận giá trị |

Ba lựa chọn thiết kế cần giải thích rõ:

1. **Đo đến cả hai phía, không dừng ở gửi lời mời:** Điều này bám vào nhu cầu người giao biết việc đã được nhận; nó vẫn cần lời kể để kiểm chứng họ có bớt hỏi lại không.
2. **Giữ nhiệm vụ đích khi đổi tài khoản:** Khôi phục đúng ngữ cảnh giảm việc làm lại và tránh ghép nhầm hành trình, nhưng phải kiểm tra lại quyền khi truy cập.
3. **Tách “chưa đạt” khỏi “chưa đo được”:** Mất khóa nối không chứng minh người dùng thất bại. Đánh dấu chất lượng dữ liệu giúp tránh sửa trải nghiệm theo một điểm gãy giả.

Nhánh ngoại lệ AC6 ngăn tối ưu tỷ lệ truy cập bằng cách bỏ kiểm tra quyền. Nếu thử nghiệm làm tăng xác nhận nhưng xuất hiện truy cập trái phép đã xác minh, đội dừng mở rộng biến thể, xử lý rủi ro và kiểm tra lại phân quyền trước khi xem xét tiếp. Đây là điều kiện bảo vệ, không phải một ngưỡng tăng trưởng được phép bù trừ.

## 7. Chuyển phát hiện thành ưu tiên và kiểm chứng

### Ưu tiên theo giá trị có thể phục hồi

Một điểm gãy đáng ưu tiên khi nó ảnh hưởng đến kết quả quan trọng, xảy ra với nhóm có nhu cầu phù hợp và có cơ hội khắc phục thực tế. Khi so sánh các phát hiện, cân nhắc:

- **Phạm vi:** bao nhiêu hành trình đủ điều kiện bị ảnh hưởng, tính trên mẫu số nào?
- **Mức độ hậu quả:** chậm một chút, phải làm lại, mất kết quả, chia sẻ nhầm hay mất tin tưởng?
- **Khả năng khôi phục:** người dùng tự sửa được hay phải chờ hỗ trợ? Có biết mình đang mắc lỗi không?
- **Độ chắc của bằng chứng:** có quan sát được cơ chế hay mới chỉ thấy hai số liệu đi cùng nhau?
- **Công sức và rủi ro thay đổi:** sửa một chỗ có làm hỏng quyền truy cập hoặc nhánh khác không?
- **Mức phù hợp chiến lược:** việc sửa giúp nhóm người dùng mục tiêu nhận giá trị nào?

Không dùng một công thức chấm điểm để che sự thiếu chắc chắn. Nếu chỉ có ước lượng, ghi phạm vi và giả định. Một lỗi ít gặp nhưng có thể làm lộ dữ liệu vẫn cần xử lý dù không tạo thay đổi lớn trên phễu tổng.

### Phân biệt ba loại việc tiếp theo

| Tình trạng phát hiện | Việc phù hợp |
|---|---|
| Chưa biết bước nào thật sự hỏng vì dữ liệu đứt | Sửa cách đo và kiểm tra bằng các hành trình được phép quan sát |
| Biết nơi rời bỏ nhưng chưa biết vì sao | Quan sát các trường hợp bị chặn, đã tự khắc phục và đã thành công |
| Đã xác nhận một cơ chế gây cản trở | Thử giải pháp nhắm vào cơ chế đó, kèm kiểm tra kết quả và tác dụng phụ |

Không phải phát hiện nào cũng cần thử nghiệm ngẫu nhiên. Một lỗi quyền truy cập đã xác nhận cần được sửa và kiểm thử phù hợp. Khi có nhiều cách cải thiện đều hợp lý và cần đánh giá tác động, thử nghiệm có đối chứng có thể giúp phân biệt ảnh hưởng của thay đổi với biến động nền.

### Viết giả thuyết cải thiện theo cơ chế

Với ví dụ lời mời, có thể viết:

> Nếu trang mở lời mời giải thích tài khoản hiện tại không có quyền và cho phép chuyển sang tài khoản phù hợp mà vẫn giữ liên kết nhiệm vụ, nhiều người nhận ở nhánh khác hệ thống tài khoản sẽ xem được đúng việc. Nếu việc truy cập là điểm gãy chính, số hành trình đạt xác nhận hai phía cũng sẽ tăng. Quyền truy cập phải tiếp tục được kiểm tra ở phía hệ thống; không tự mở quyền chỉ để tăng tỷ lệ hoàn thành.

Giả thuyết này chỉ rõ:

1. Nhóm gặp vấn đề.
2. Cơ chế cản trở.
3. Thay đổi dự kiến.
4. Hành vi trung gian cần cải thiện.
5. Kết quả có ý nghĩa cần theo dõi.
6. Điều không được đánh đổi.

### Đặt thước đo trước khi triển khai

Với thử nghiệm cải thiện lời mời, một kế hoạch đo có thể gồm:

- **Chỉ số kết quả:** tỷ lệ hành trình đủ điều kiện đạt xác nhận hai phía trong thời gian đã định.
- **Chỉ số chẩn đoán:** tỷ lệ người nhận xem đúng nhiệm vụ, tỷ lệ chuyển tài khoản thành công và lỗi truy cập còn lại.
- **Thời gian:** phân bố thời gian đến giá trị trong nhóm đạt, luôn đi kèm tỷ lệ đạt của toàn bộ nhóm đủ điều kiện.
- **Chỉ số bảo vệ:** truy cập trái phép được xác nhận, chia sẻ nhầm nhiệm vụ, gửi lời mời lặp, yêu cầu hỗ trợ và dấu hiệu người dùng xác nhận nhầm.
- **Bằng chứng định tính:** người nhận có hiểu mình vừa làm gì không; người giao có còn phải hỏi lại để biết việc đã được nhận không.

Chọn ngưỡng thành công dựa trên dữ liệu nền, mức thay đổi có ý nghĩa và khả năng phát hiện của thiết kế thử nghiệm. Không lấy một con số đẹp làm mục tiêu rồi thu thập dữ liệu đến khi vượt ngưỡng.

Nếu thử nghiệm ngẫu nhiên trên sản phẩm cộng tác, cần tránh việc hai người trong cùng nhóm nhận hai luồng không tương thích. Có thể phân bổ theo nhóm và phân tích phù hợp với đơn vị phân bổ, thay vì mặc định mỗi lượt nhấp là một quan sát độc lập. Chờ đủ cửa sổ quan sát của các nhóm trước khi so sánh kết quả.

### Diễn giải kết quả để chọn bước tiếp

| Kết quả quan sát | Cách đọc và việc tiếp theo |
|---|---|
| Xem nhiệm vụ tăng, xác nhận hai phía không tăng | Đã cải thiện truy cập nhưng còn điểm gãy phía sau; xem việc hiểu nhiệm vụ, xác nhận và phản hồi cho người giao |
| Xác nhận tăng nhưng người giao vẫn phải hỏi lại | Chỉ báo có thể chưa đại diện tốt cho giá trị, hoặc chất lượng xác nhận chưa đủ |
| Phễu tăng nhưng truy cập nhầm xuất hiện | Không chấp nhận đánh đổi an toàn để đạt chỉ số; xử lý rủi ro và kiểm tra lại phân quyền |
| Không thấy cải thiện, dữ liệu đủ tin cậy | Xem lại cơ chế, mức thực thi của giải pháp và nhóm chịu tác động, không tự kết luận người dùng không có nhu cầu |
| Dữ liệu quá ít hoặc khoảng bất định quá rộng | Kết quả chưa đủ để quyết định; không gọi là thành công hoặc thất bại chắc chắn |

Những điểm gãy cần sửa ngay, những giả thuyết cần nghiên cứu và những cải thiện đã đủ bằng chứng nên được thể hiện khác nhau trên lộ trình. Điều đó giúp đội không biến mọi ghi chú trên bản đồ hành trình thành một tính năng phải xây.

## 8. Mẫu ghi nhận phát hiện

### Mẫu phát hiện để trao đổi trong đội

```text
Tên phát hiện:
Nhóm người dùng, vai trò và bối cảnh:
Mục tiêu thật của hành trình:
Điểm bắt đầu, điểm kết thúc và cửa sổ quan sát:
Khoảnh khắc giá trị đang giả thuyết:
Chỉ báo quan sát được và điều chỉ báo chưa chứng minh:
Chặng có dấu hiệu gãy:
Kỳ vọng của người dùng / thực tế xảy ra:
Hậu quả và cách khắc phục hiện tại:
Bằng chứng định tính:
Bằng chứng định lượng, mẫu số và cách nối hành trình:
Giả thuyết nguyên nhân và các cách giải thích khác:
Mức chắc chắn, dữ liệu còn thiếu:
Việc kiểm chứng hoặc thay đổi tiếp theo:
Chỉ số kết quả và điều không được đánh đổi:
Người chịu trách nhiệm, thời điểm xem lại:
```

Mẫu này giúp giữ mạch từ nhu cầu đến quyết định. Không bắt buộc mọi ô phải có câu trả lời ngay; ô chưa biết phải được để rõ là chưa biết, kèm cách tìm bằng chứng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Gọi `project_created` là “đã nhận giá trị” mà không đối chiếu công việc thật | Nhầm bước kỹ thuật với kết quả; đội có thể tăng tạo dự án nhưng không cải thiện phối hợp | Sai: “Tạo dự án = thành công”. Đúng: viết kết quả hai bên cần đạt, chọn chuỗi chỉ báo phù hợp rồi kiểm tra bằng quan sát và lời kể |
| Kết luận mọi người rời lời mời đều không hiểu giao diện | Gộp sai tài khoản, không còn nhu cầu, chờ đồng nghiệp và mất dữ liệu thành một nguyên nhân | Tách theo nhánh; quan sát cả người bị chặn, tự khôi phục và thành công; ghi riêng quan sát, diễn giải và điều còn chưa biết |
| Chọn bước có tỷ lệ rời cao nhất để sửa trước | Mẫu số khác nhau và mức hậu quả khác nhau; lỗi an toàn ít gặp có thể bị bỏ qua | Báo cả số lượng, mẫu số, mức độ hậu quả, khả năng khôi phục và độ chắc bằng chứng trước khi chốt ưu tiên |
| Ghép người giao tạo nhiệm vụ A với người nhận xem nhiệm vụ B | Khóa nối thiếu hoặc chỉ ghép theo nhóm; phễu tạo thành công không có thật | Nối bằng hành trình, nhóm, nhiệm vụ và vai trò; loại dữ liệu thử; khử trùng và kiểm tra một số chuỗi sự kiện đủ quyền truy cập |
| Báo “thời gian đến giá trị là 18 giờ” cho cả 200 hành trình | Chỉ đo ở 60 hành trình đã đạt làm che 140 hành trình còn lại | Ghi “60/200 đạt trong bảy ngày; trung vị trong 60 hành trình đạt là 18 giờ”; giữ riêng người chưa đạt, không gán thời gian bằng 0 |
| Suy rộng bốn phiên lỗi trong sáu phiên thành tỷ lệ lỗi của toàn bộ người dùng | Mẫu nhỏ, tuyển có chủ đích và không đại diện; quyết định quy mô dựa trên ước lượng sai | Chỉ kết luận cơ chế đã xuất hiện trong mẫu; dùng dữ liệu phân nhánh đáng tin cậy hoặc nghiên cứu bổ sung để ước lượng phạm vi |
| Tự xác nhận khi trang tải, hoặc bỏ kiểm tra quyền để tăng phễu | Chỉ báo bị thao túng; người dùng có thể chưa nhận việc hoặc bị lộ dữ liệu | Giữ hành động xác nhận chủ động, kiểm tra quyền tại hệ thống, theo dõi truy cập sai và việc còn phải hỏi lại; dừng mở rộng nếu có truy cập trái phép được xác minh |

## Bài thực hành

Các dữ kiện dưới đây đều là giả định và **bốn bài độc lập**, không cộng mẫu hoặc kết quả giữa các bài. Làm theo thứ tự từ phân biệt giá trị đến kiểm tra biên và thiết kế kiểm chứng.

### Bài 1. Chọn khoảnh khắc giá trị cho đặt phòng họp

**Đầu vào:** Một nhân viên cần phòng đủ chỗ cho buổi họp lúc 10 giờ. Họ lưu đặt chỗ lúc 9 giờ, nhận email lúc 9 giờ 01, quét thẻ vào đúng phòng lúc 9 giờ 55 và bắt đầu họp lúc 10 giờ mà không phải đổi phòng. Email không chứng minh thẻ có quyền mở cửa; quét thẻ cũng chưa chứng minh phòng đáp ứng nhu cầu cuộc họp.

**Đầu ra:** Phân loại ít nhất ba dấu mốc thành thao tác, chỉ báo hoặc kết quả có ích; viết một giả thuyết khoảnh khắc giá trị; nêu một cách kiểm chứng và một điều sự kiện quét thẻ chưa chứng minh.

### Bài 2. Tính phễu và báo thời gian đến giá trị

**Đầu vào:** Sản phẩm chuyển tệp có 100 hành trình đủ cửa sổ 48 giờ. Các chặng lồng nhau, nối đúng cùng tệp và đúng hai vai trò: bắt đầu tải 100; tải xong 80; tạo và gửi liên kết 50; đúng người nhận mở tệp 30; người nhận chủ động xác nhận tệp dùng được và người gửi xem xác nhận 20. Trung vị thời gian từ bắt đầu tải đến xem xác nhận là 12 giờ trong 20 hành trình đã đạt.

**Đầu ra:** Tính bốn tỷ lệ qua chặng và tỷ lệ đạt chỉ báo từ đầu; viết hai câu báo cáo thời gian không che người chưa đạt; chỉ ra một kết luận nhân quả chưa thể rút ra từ phễu.

### Bài 3. Kiểm tra nối hành trình và trường hợp ngoài cửa sổ

**Đầu vào:** Có ba hành trình độc lập, đều đã quan sát đủ 168 giờ tính từ lúc bắt đầu. Nhiệm vụ, người giao và người nhận mục tiêu đã cố định; chỉ sự kiện đúng nhiệm vụ, đúng vai trò, đúng thứ tự và xảy ra trong 168 giờ mới được tính. Không có sự kiện nào khác ngoài bảng; thời gian là giờ từ lúc bắt đầu mỗi hành trình.

| Hành trình / nhiệm vụ mục tiêu / người nhận / người giao | Sự kiện xem | Xác nhận chủ động | Người giao xem xác nhận |
|---|---|---|---|
| J1 / A / R1 / G1 | R1 xem A lúc 1 giờ | R1 xác nhận A lúc 2 giờ | G1 xem xác nhận A lúc 3 giờ |
| J2 / B / R2 / G2 | R2 xem B lúc 1 giờ | R2 xác nhận C lúc 2 giờ | G2 có sự kiện xem xác nhận B lúc 3 giờ |
| J3 / D / R3 / G3 | R3 xem D lúc 20 giờ | R3 xác nhận D lúc 170 giờ | G3 xem xác nhận D lúc 171 giờ |

**Đầu ra:** Xác định hành trình nào đạt chỉ báo trong cửa sổ, tính tỷ lệ; nêu cách xử lý J2 trong báo cáo chất lượng dữ liệu và cách mô tả J3 mà không gọi người dùng thất bại vĩnh viễn. Không tự sửa mã nhiệm vụ C thành B.

### Bài 4. Thiết kế kiểm chứng điểm gãy sau thao tác thành công

**Đầu vào:** Công cụ thu thập phản hồi có 40 nhóm mới dùng cho một đợt nghiên cứu thật, đều đủ cửa sổ 72 giờ. Có 32 nhóm gửi được khảo sát, 16 nhóm nhận ít nhất một phản hồi thật và sáu nhóm dùng phản hồi để ghi lại một quyết định sản phẩm có dẫn chứng. Trong năm phiên phỏng vấn thuộc nhóm đã nhận phản hồi, ba nhóm không biết chỗ tổng hợp kết quả; hai nhóm đã tổng hợp được nhưng chưa đến lịch ra quyết định. Đội đề nghị gửi thông báo nhắc mở báo cáo. Phản hồi có thể chứa thông tin riêng tư; người xem phải có quyền của nhóm.

**Đầu ra:** Viết một phát biểu điểm gãy có bằng chứng và giới hạn; đề xuất một giả thuyết cùng cách kiểm chứng; chọn chỉ số kết quả, chỉ số chẩn đoán và hai điều không được đánh đổi; viết hai tiêu chí Given–When–Then, trong đó một tiêu chí xử lý người không có quyền. Không đặt ngưỡng thành công hoặc tuyên bố thông báo chắc chắn có tác dụng khi chưa có dữ liệu hỗ trợ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Đặt phòng họp:** Lưu đặt chỗ và nhận email là thao tác/phản hồi hệ thống; quét thẻ là chỉ báo truy cập; bắt đầu họp đúng lúc trong phòng phù hợp là kết quả có ích gần nhu cầu nhất. Giả thuyết: với nhân viên cần tổ chức cuộc họp, giá trị xuất hiện khi có thể dùng phòng phù hợp đúng khung giờ mà không phải tìm phòng thay thế. Kiểm chứng bằng dữ liệu đặt chỗ, truy cập và trao đổi sau cuộc họp. Quét thẻ chưa chứng minh phòng đủ chỗ hoặc thiết bị hoạt động, nên không dùng một sự kiện đó thay cho toàn bộ kết quả.
2. **Phễu chuyển tệp:** Bốn tỷ lệ qua chặng là 80/100 = **80%**; 50/80 = **62,5%**; 30/50 = **60%**; 20/30 ≈ **66,7%**. Tỷ lệ đạt từ đầu là 20/100 = **20%**. Báo cáo: “Trong 48 giờ, 20/100 hành trình đạt chỉ báo; 80/100 chưa ghi nhận đạt trong cửa sổ này. Trung vị thời gian đến chỉ báo trong 20 hành trình đã đạt là 12 giờ.” Không thể kết luận việc tạo liên kết gây ra giá trị hay chỉ cần ép xác nhận sẽ cải thiện trải nghiệm; phễu mô tả chuỗi hành vi, không tự xác lập nguyên nhân.
3. **Khóa nối và biên thời gian:** Chỉ J1 đạt đầy đủ điều kiện; tỷ lệ ghi nhận hợp lệ là 1/3 ≈ **33,3%**. J2 không có xác nhận hợp lệ cho B dù có sự kiện xem xác nhận B, nên cần gắn cờ chuỗi không nhất quán và kiểm tra nguồn phát sự kiện; không được coi chắc chắn là điểm gãy trải nghiệm hay đổi C thành B để khép phễu. J3 chưa đạt trong 168 giờ, nhưng đã đạt ngoài cửa sổ ở giờ 171; có thể báo riêng việc hoàn tất muộn, không cộng vào tử số 168 giờ. Tỷ lệ 1/3 mô tả dữ liệu hợp lệ đang có và phải đi kèm cảnh báo về J2, không phải kết luận chắc chắn rằng 2/3 người dùng thất bại.
4. **Phản hồi dẫn đến quyết định:** Phát biểu mẫu: “Trong 40 nhóm, 16 nhóm nhận phản hồi và sáu nhóm ghi lại quyết định có dẫn chứng trong 72 giờ; ba trong năm phiên phỏng vấn gặp khó tìm phần tổng hợp, còn hai nhóm chưa đến lịch quyết định. Chưa biết mức phổ biến từng nguyên nhân trong toàn bộ nhóm.” Giả thuyết: thông báo có đường dẫn tới báo cáo đúng quyền giúp nhóm đang cần ra quyết định tìm được tổng hợp; thử khả năng tìm báo cáo trước, sau đó đánh giá tác động theo nhóm nếu đủ điều kiện thử nghiệm. Chỉ số kết quả là tỷ lệ nhóm đủ điều kiện ghi lại quyết định có dẫn chứng trong 72 giờ; chẩn đoán là tỷ lệ người đúng quyền mở báo cáo. Hai điều không được đánh đổi: lộ phản hồi cho người không có quyền và gây quá tải bằng nhắc lặp. AC thường: **Given** thành viên có quyền của nhóm và báo cáo có phản hồi, **When** họ mở thông báo, **Then** vào đúng báo cáo nhóm và có thể truy về phản hồi làm căn cứ. AC ngoại lệ: **Given** người mở không có quyền hoặc quyền đã bị thu hồi, **When** họ dùng liên kết, **Then** không lộ báo cáo, có hướng dẫn xin quyền đúng quy trình. Chưa đạt quyết định trong 72 giờ có thể do lịch công việc, nên không ép người dùng ghi quyết định giả để tăng chỉ số.

</details>

## Câu hỏi tự kiểm tra

Dùng tình huống 200 hành trình ở phần 6, trả lời trước khi đọc phần gợi ý:

1. Vì sao “tạo xong dự án” chưa đủ để khẳng định nhóm đã nhận giá trị phối hợp?
2. Trong nhánh lời mời khác hệ thống tài khoản, tỷ lệ người nhận xem được nhiệm vụ là bao nhiêu? Tỷ lệ hoàn tất xác nhận tính trên những người đã xem là bao nhiêu?
3. Có thể kết luận toàn bộ 22 hành trình chưa xem được nhiệm vụ ở nhánh này đều bị sai tài khoản không? Vì sao?
4. Hãy nêu hai cách cải thiện tỷ lệ xác nhận nhưng không tạo thêm giá trị thật.
5. Nếu chỉ được làm một vòng nghiên cứu ngắn trước khi sửa, bạn muốn quan sát thêm những trường hợp nào và tìm câu trả lời gì?
6. Sau một thay đổi, tỷ lệ xem nhiệm vụ tăng nhưng người giao vẫn nhắn hỏi lại. Bạn sẽ điều tra điều gì tiếp theo?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Dự án mới chỉ là nơi chứa việc. Chưa biết nhiệm vụ có đến đúng người, có được hiểu và nhận hay người giao có bớt việc kiểm tra không.
2. Tỷ lệ xem được là 18/40 = **45%**. Trong 18 hành trình đã xem, 4 hành trình hoàn tất xác nhận hai phía, tương đương khoảng **22,2%**. Hai tỷ lệ dùng mẫu số khác nhau; không được thay thế cho nhau.
3. Chưa thể kết luận. Bốn phiên có lỗi trong sáu phiên quan sát chứng minh cơ chế tồn tại trong mẫu đó, không xác định nguyên nhân của từng hành trình còn lại. Cần kiểm tra thêm lỗi gửi, địa chỉ sai, chưa có nhu cầu, sai tài khoản và thiếu dữ liệu.
4. Ví dụ: tự động đánh dấu xác nhận khi trang vừa tải; ép người nhận bấm xác nhận trước khi đọc nội dung. Cả hai có thể làm chỉ số tăng trong khi mức hiểu và khả năng phối hợp không tăng.
5. Nên có cả người bị chặn, người từng bị chặn nhưng tự vượt qua và người thành công ở cùng nhánh. Quan sát đường đi từ lời mời đến đúng nhiệm vụ, tài khoản họ dùng, cách họ hiểu thông báo và cách người giao biết kết quả. Cần tuyển và ghi nhận có chủ đích, không giả vờ mẫu nhỏ đại diện cho mọi người dùng.
6. Kiểm tra xác nhận có đến đúng người giao không, nhãn trạng thái có được hiểu không, người nhận có hiểu việc và hạn không, và người giao đang hỏi để biết “đã nhận” hay hỏi về tiến độ. Nếu họ hỏi tiến độ, đó có thể là nhu cầu khác, không nhất thiết là thất bại của việc xác nhận đã nhận.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ vai trò, nhu cầu, điểm bắt đầu và điểm kết thúc của đúng hành trình đang phân tích.
- [ ] Viết khoảnh khắc giá trị bằng kết quả có ích, kèm điều chỉ báo hành vi chưa chứng minh.
- [ ] Vẽ cả điểm bàn giao giữa người dùng, kênh ngoài sản phẩm và đường khôi phục khi bị chặn.
- [ ] Phân biệt quan sát, lời giải thích của người dùng, giả thuyết nguyên nhân và bằng chứng còn thiếu.
- [ ] Nối đúng hành trình, nhóm, nhiệm vụ và vai trò; kiểm tra thứ tự sự kiện, dữ liệu trùng và dữ liệu thiếu.
- [ ] Ghi mẫu số từng tỷ lệ, quy tắc loại dữ liệu thử và cửa sổ quan sát đủ cho toàn bộ tập phân tích.
- [ ] Báo thời gian đến giá trị cùng tỷ lệ đạt và số hành trình chưa đạt, không gán thời gian bằng 0 cho người chưa đạt.
- [ ] Tách các nhánh có điều kiện truy cập hoặc bối cảnh khác nhau trước khi kết luận từ số trung bình.
- [ ] Viết ít nhất một tiêu chí khôi phục và một tiêu chí từ chối truy cập khi sai tài khoản, hết hạn hoặc thu hồi quyền.
- [ ] Chọn việc tiếp theo dựa trên cơ chế, mức hậu quả và độ chắc bằng chứng, không chỉ dựa vào tỷ lệ rời.
- [ ] Đặt chỉ số kết quả, chẩn đoán và điều kiện bảo vệ trước khi thử thay đổi; xác định người phụ trách và thời điểm xem lại.
- [ ] Chỉ thu dữ liệu cần thiết, loại nội dung nhạy cảm khỏi sự kiện và giới hạn quyền đọc bằng chứng nghiên cứu.

## Kết luận

Khoảnh khắc giá trị phải gắn với tiến bộ thật trong hoàn cảnh của người dùng. Điểm gãy phải được mô tả bằng khoảng cách giữa kỳ vọng và kết quả, không chỉ bằng một chỗ rơi trên phễu. Khi ghép đúng hành trình, đọc đúng mẫu số, kiểm tra cơ chế và giữ riêng điều đã biết với điều còn giả thuyết, đội sản phẩm có thể ưu tiên những thay đổi giúp người dùng đạt kết quả, thay vì chỉ tối ưu đường đi qua giao diện.

## Tài liệu tham khảo

- [GOV.UK Service Manual: Creating an experience map](https://www.gov.uk/service-manual/user-research/creating-an-experience-map)  
  Tra cách xây bản đồ trải nghiệm từ nghiên cứu, nhận diện các giai đoạn và điểm chạm để không chỉ nhìn các màn hình trong sản phẩm.
- [GOV.UK Service Manual: Measuring the success of your service](https://www.gov.uk/service-manual/measuring-success/measuring-the-success-of-your-service)  
  Tra cách kết hợp thước đo hiệu quả với bằng chứng khác khi đánh giá dịch vụ có thực sự đáp ứng nhu cầu hay không.
- [GOV.UK Service Manual: How to set performance metrics for your service](https://www.gov.uk/service-manual/measuring-success/how-to-set-performance-metrics-for-your-service)  
  Tra cách chuyển mục đích dịch vụ thành chỉ số đo lường; dùng để rà sự phù hợp giữa kết quả cần đạt và chỉ báo đang chọn.
- [W3C WAI: Understanding Success Criterion 3.3.1 — Error Identification](https://www.w3.org/WAI/WCAG22/Understanding/error-identification)  
  Tra yêu cầu nhận diện và mô tả lỗi cho người dùng; hỗ trợ rà điểm gãy do lỗi không được giải thích, không thay thế nghiên cứu nguyên nhân của cả hành trình.
