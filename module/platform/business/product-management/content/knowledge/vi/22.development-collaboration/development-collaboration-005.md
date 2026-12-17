# Giải quyết câu hỏi trong quá trình phát triển và giảm thời gian chờ

> **Trọng tâm bài học:** Biến câu hỏi phát sinh thành quyết định đủ rõ để triển khai và kiểm thử, thay vì chỉ thúc người khác trả lời nhanh. **Nguyên tắc cốt lõi:** Đưa câu hỏi đến đúng người có thẩm quyền, tiếp tục phần việc độc lập an toàn và chỉ đóng vòng khi quyết định đã được ghi nhận, cập nhật và người thực hiện xác nhận đủ rõ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt câu hỏi làm rõ, quyết định sản phẩm, quyết định kỹ thuật và yêu cầu thay đổi phạm vi.
- Viết một câu hỏi đủ bối cảnh để người nhận có thể quyết định mà không phải hỏi lại nhiều vòng.
- Phân loại mức độ chặn công việc, chỉ định người phụ trách và đặt mốc phản hồi phù hợp.
- Dùng trao đổi bất đồng bộ, cuộc trao đổi ngắn và cơ chế chuyển cấp đúng tình huống.
- Ghi nhận quyết định, cập nhật tiêu chí chấp nhận và xác nhận người thực hiện đã hiểu.
- Theo dõi thời gian chờ mà không biến tốc độ trả lời thành mục tiêu thay thế cho chất lượng sản phẩm.

Các quy tắc và số liệu minh họa dưới đây là giả định phục vụ học tập. Nhóm cần thống nhất cách áp dụng theo rủi ro, giờ làm việc và thẩm quyền thực tế của mình.

## 1. Xác định điều gì đang thực sự thiếu

Trong lúc phát triển, một câu hỏi nhỏ như “Khi người nhận đã là thành viên thì hệ thống làm gì?” có thể khiến cả giao diện, kiểm thử và tài liệu bị treo. Tài liệu ban đầu càng dài cũng không bảo đảm mọi tình huống đã được quyết định. Điều cần thiết là một cách xử lý câu hỏi giúp người đúng đưa ra quyết định đúng lúc, rồi chuyển quyết định đó thành thông tin mà nhóm có thể sử dụng.

Trong quản lý sản phẩm, việc này nối liền mục tiêu người dùng với công việc triển khai. Product Manager (PM) làm rõ vấn đề, ý định và đánh đổi về giá trị; kỹ sư quyết định giải pháp kỹ thuật trong phạm vi trách nhiệm; thiết kế làm rõ tương tác; kiểm thử giúp chỉ ra các trường hợp chưa thống nhất. Không nên để PM trở thành nơi phải duyệt mọi chi tiết, cũng không để người triển khai phải tự đoán những điều có thể thay đổi quyền truy cập, phạm vi hay lời hứa với người dùng.

“Chưa rõ yêu cầu” là một nhãn quá rộng. Trước khi tìm người trả lời, hãy chỉ ra loại thông tin hoặc quyết định còn thiếu.

| Loại câu hỏi | Dấu hiệu | Người thường cần tham gia | Đầu ra hữu ích |
|---|---|---|---|
| Làm rõ ý định đã thống nhất | Hai người hiểu khác nhau cùng một tiêu chí | PM, thiết kế, kiểm thử hoặc người viết tiêu chí | Cách hiểu cụ thể và ví dụ biên |
| Thiếu quyết định sản phẩm | Chưa chọn hành vi tác động đến giá trị hoặc trải nghiệm | Người có quyền quyết định sản phẩm, có ý kiến kỹ thuật và thiết kế | Lựa chọn, lý do, đánh đổi và phạm vi |
| Thiết kế kỹ thuật | Có nhiều cách hiện thực cùng một hành vi | Kỹ sư hoặc người phụ trách kỹ thuật | Giải pháp, ràng buộc và cách kiểm chứng |
| Thiếu bằng chứng | Chưa biết người dùng thực sự cần gì hoặc hệ thống có đáp ứng được không | Nghiên cứu, phân tích dữ liệu hoặc kỹ thuật | Kết quả kiểm chứng, mức tin cậy và giới hạn |
| Phụ thuộc bên ngoài | Đang cần một nhóm hoặc nhà cung cấp khác cung cấp thông tin | Đầu mối phụ thuộc và người điều phối | Cam kết tiếp theo, mốc cập nhật và phương án dự phòng |
| Thay đổi phạm vi | Đề xuất thêm hành vi không có trong thỏa thuận hiện tại | PM cùng nhóm triển khai và bên liên quan phù hợp | Chấp thuận hoặc từ chối thay đổi, tác động đến kế hoạch |

Ví dụ, “Nên dùng hàng đợi nào để gửi thư mời?” thường thuộc trách nhiệm kỹ thuật. “Có cần tự gửi lại thư sau khi thất bại không?” cần làm rõ cả trải nghiệm mong muốn và khả năng hệ thống. “Nhân tiện thêm tính năng mời hàng loạt được không?” là một đề xuất thay đổi phạm vi, không nên được giải quyết âm thầm trong chuỗi bình luận của một lỗi nhỏ.

Một câu hỏi có thể đi qua nhiều loại. PM cần giúp tìm đúng nơi ra quyết định, thay vì nhận hết hoặc chuyển hết sang kỹ thuật.

### Đừng nhầm câu hỏi với sự cố

Nếu hành vi đang gây mất dữ liệu, lộ thông tin hoặc gián đoạn cho người dùng thật, nhóm phải dùng quy trình xử lý sự cố tương ứng. Danh sách câu hỏi phát triển không thay thế kênh khẩn cấp. Ngược lại, một câu hỏi triển khai chưa được trả lời không tự động là sự cố cần đánh thức cả nhóm.

## 2. Tách thời gian trả lời khỏi thời gian hoàn thành

Có ít nhất ba mốc khác nhau:

1. **Tiếp nhận:** đã thấy câu hỏi, hiểu mức độ ảnh hưởng và biết ai đang giữ việc.
2. **Có hướng xử lý:** đã quyết định, hoặc đã nêu rõ bằng chứng còn thiếu cùng thời điểm cập nhật tiếp theo.
3. **Đóng câu hỏi:** quyết định đã được ghi tại nguồn chính, người thực hiện xác nhận đủ rõ để tiếp tục và các công việc phát sinh có nơi theo dõi.

“Đã xem” chỉ chứng minh mốc thứ nhất. “Sẽ bàn sau” không tạo ra mốc thứ hai nếu thiếu người phụ trách và thời gian cụ thể. Một câu trả lời trong tin nhắn riêng cũng chưa đủ đóng câu hỏi nếu người kiểm thử và các kỹ sư khác vẫn đang dùng phiên bản yêu cầu cũ.

Có thể biểu diễn luồng tối giản như sau:

```mermaid
flowchart TD
    A["Ghi câu hỏi cùng tác động"] --> B["Phân loại và chỉ định người giữ việc"]
    B --> C{"Đủ dữ kiện và đúng thẩm quyền?"}
    C -- "Chưa" --> D["Nêu thiếu hụt và mốc cập nhật"]
    D -- "Quá mốc hoặc vượt quyền" --> E["Chuyển cấp đúng người"]
    E --> C
    D -- "Có bằng chứng mới" --> C
    C -- "Có" --> F["Ghi quyết định và cập nhật tiêu chí"]
    F --> G{"Người triển khai xác nhận đủ rõ?"}
    G -- "Chưa" --> B
    G -- "Rồi" --> H["Đóng và theo dõi công việc phát sinh"]
```

Không cần tạo công cụ riêng cho mỗi trạng thái. Một mục trên hệ thống quản lý công việc hiện có thường đủ, miễn là ai cũng nhìn thấy người đang giữ việc và bước tiếp theo. Trạng thái “chờ” phải kèm “chờ ai, chờ điều gì, đến lúc nào sẽ kiểm tra lại”.

## 3. Viết câu hỏi có thể ra quyết định

Một câu hỏi tốt làm giảm chi phí hiểu lại vấn đề. Người nhận không phải lần ngược hàng chục tin nhắn mới biết đoạn nào đang chặn triển khai.

### Mẫu câu hỏi ngắn

```text
Mã câu hỏi và liên kết công việc:
Hành vi hoặc quyết định còn thiếu:
Bối cảnh và mục tiêu người dùng:
Đã kiểm tra ở đâu, điều gì vẫn chưa rõ:
Các phương án và hệ quả chính:
Đề xuất của người hỏi, nếu có:
Phần việc bị chặn và phần vẫn có thể tiếp tục:
Cần quyết định trước mốc nào, vì sao:
Người được đề nghị phụ trách:
```

Không phải câu hỏi nào cũng cần điền thành biểu mẫu dài. Một chi tiết nhỏ có thể được viết trong vài dòng, nhưng vẫn phải chỉ rõ hành vi cần quyết định và ảnh hưởng của việc chưa trả lời. Trường “đề xuất” giúp cuộc trao đổi có điểm bắt đầu; đó không phải quyết định đã được duyệt.

### Ví dụ chưa đủ rõ

> Luồng mời người dùng bị thiếu trường hợp trùng email. Chốt giúp em sớm nhé.

Người nhận chưa biết email trùng với thư mời đang chờ hay thành viên hiện hữu, thiếu ở giao diện hay xử lý máy chủ, và “sớm” là trước lúc nào.

### Ví dụ có thể xử lý

> Q-31, liên quan tác vụ INV-42. Khi quản trị viên nhập email của một thành viên đã thuộc dự án, tiêu chí hiện tại chưa nêu hành vi. Mục tiêu là tránh mời lặp và giúp quản trị viên hiểu vì sao không có thư mới. Đã kiểm tra mục “gửi lời mời” trong yêu cầu nhưng chưa thấy trường hợp này. Đề xuất hiển thị “Người này đã là thành viên của dự án” và không tạo lời mời mới. Thiết kế có thể giữ nguyên ô nhập để sửa email. Phần kiểm thử trường hợp trùng đang chờ; các trường hợp email mới vẫn tiếp tục được. Cần chốt trước 11:00 hôm nay để hoàn tất bộ kiểm thử. Nhờ PM phụ trách xác nhận hành vi; kỹ thuật phụ trách cách tránh thao tác lặp.

Ví dụ này tách yêu cầu về hành vi khỏi cách hiện thực. Nó cũng không yêu cầu PM chọn cơ chế lưu trữ hay triển khai chống lặp.

### Những dữ kiện nên đính kèm khi cần

- Ảnh chụp màn hình có đánh dấu đúng trạng thái đang hỏi.
- Bước tái hiện và kết quả mong muốn nếu đang xử lý sai lệch hành vi.
- Ví dụ đầu vào và đầu ra đã loại bỏ dữ liệu cá nhân không cần thiết.
- Tiêu chí chấp nhận hoặc quyết định cũ đang có cách hiểu khác nhau.
- Mốc tích hợp, kiểm thử hay ra mắt thực sự bị ảnh hưởng.

Chỉ chia sẻ thông tin mà người nhận được phép xem. Không đưa thông tin khách hàng thật vào kênh rộng chỉ để câu hỏi dễ hiểu hơn.

## 4. Phân loại mức độ chặn và quy tắc phản hồi

Mức độ chặn phải dựa vào công việc và rủi ro, không dựa vào người hỏi gửi nhiều tin nhắn đến mức nào.

| Nhóm | Điều kiện minh họa | Cách xử lý |
|---|---|---|
| Chặn nghiêm trọng | Không thể tiếp tục phần quan trọng; chưa có đường đi an toàn; chậm sẽ làm lỡ mốc gần | Báo trực tiếp người phụ trách, xác nhận đã tiếp nhận, hẹn mốc quyết định hoặc chuyển cấp |
| Chặn một phần | Một nhánh bị treo nhưng còn công việc độc lập có giá trị | Ghi câu hỏi, chỉ rõ nhánh bị treo, xử lý trong khung thời gian đã thống nhất |
| Không chặn ngay | Chi tiết có thể hoàn thiện sau mà không gây làm lại đáng kể | Gom vào lượt làm rõ định kỳ, có người giữ việc và hạn trước khi tích hợp hoặc phát hành |

Không gắn nhãn “không chặn” cho vấn đề quyền truy cập chỉ vì giao diện vẫn có thể viết tiếp. Có thể tiếp tục một phần công việc độc lập, nhưng phần liên quan đến quyền vẫn chưa được phép tích hợp hoặc phát hành khi chưa giải quyết rủi ro.

### Ví dụ thỏa thuận trong một nhóm

Giả sử nhóm cùng làm việc 09:00–12:00 và 13:00–17:00 theo giờ Việt Nam. Nhóm có thể thử thỏa thuận:

- Với câu hỏi chặn nghiêm trọng: xác nhận tiếp nhận trong 30 phút làm việc; nếu chưa thể quyết định, trả lời bằng bước kiểm chứng tiếp theo và mốc cập nhật.
- Với câu hỏi chặn một phần: phân loại trong nửa ngày làm việc và đưa vào lượt xử lý gần nhất.
- Với câu hỏi không chặn ngay: xử lý theo lượt định kỳ, nhưng trước mốc mà nội dung đó trở thành điều kiện hoàn tất.

Đây là ví dụ, không phải chuẩn chung. Nhóm phải thống nhất trước giờ làm việc, ngày nghỉ, múi giờ, người thay thế và kênh báo gấp. Câu hỏi gửi lúc 16:50 không nên tự động bị xem là trễ sau 30 phút đồng hồ nếu thỏa thuận chỉ tính giờ làm việc. Với nhóm ở nhiều múi giờ, cần chỉ rõ khoảng giao nhau và cách bàn giao ngoài khoảng đó.

Cam kết phản hồi không đồng nghĩa cam kết ra quyết định bằng mọi giá. Khi thiếu dữ liệu quan trọng, phản hồi đúng là nêu rõ điều cần xác minh, ai làm và khi nào có kết quả.

## 5. Chỉ định quyền quyết định để tránh nút thắt PM

Mỗi câu hỏi cần một người chịu trách nhiệm kéo việc đến khi đóng. Người này không nhất thiết là người có quyền quyết định cuối cùng.

| Vai trò trong câu hỏi | Trách nhiệm |
|---|---|
| Người nêu | Mô tả chỗ chưa rõ, ảnh hưởng và xác nhận câu trả lời có dùng được không |
| Người phụ trách xử lý | Tìm đúng người, giữ mốc cập nhật, tổng hợp và thúc đẩy việc đóng |
| Người quyết định | Chọn phương án trong phạm vi được giao quyền và chịu trách nhiệm về lựa chọn |
| Người cần tham vấn | Cung cấp dữ liệu, ràng buộc hoặc đánh giá chuyên môn |
| Người cần biết | Nhận kết quả vì công việc của họ bị ảnh hưởng |

Trong nhóm nhỏ, một người có thể giữ nhiều vai trò. Điều quan trọng là quyền quyết định phải rõ, nhất là khi có bất đồng.

### Phân quyền theo nguyên tắc

- **PM:** mục tiêu người dùng, thứ tự ưu tiên, đánh đổi về phạm vi và hành vi sản phẩm trong thẩm quyền.
- **Kỹ thuật:** kiến trúc và phương án hiện thực, tính khả thi, độ tin cậy, chi phí vận hành trong ràng buộc đã thống nhất.
- **Thiết kế:** tương tác và tính nhất quán trải nghiệm trong phạm vi được giao.
- **Kiểm thử:** làm rõ cách kiểm chứng, chỉ ra trường hợp thiếu và cung cấp bằng chứng về sai lệch.
- **Chủ sở hữu chuyên môn liên quan:** các ràng buộc về bảo mật, dữ liệu hoặc nghĩa vụ đặc thù theo quy trình của tổ chức.

Đây là cách phân chia minh họa, không thay thế quyền hạn chính thức. PM không thể tự chấp thuận bỏ qua kiểm tra bảo mật để giữ lịch. Kỹ sư cũng không nên tự loại một hành vi cốt lõi của người dùng chỉ vì triển khai khó hơn dự tính.

Nếu người quyết định vắng mặt, dùng người thay thế đã được giao quyền. Nếu chưa có người thay thế, chuyển cấp để xác định người có thẩm quyền; đừng mặc nhiên coi người trả lời nhanh nhất là người được quyết định.

## 6. Chọn kênh xử lý theo độ phức tạp

### Bắt đầu bằng trao đổi bất đồng bộ khi có thể

Trao đổi bằng văn bản phù hợp khi bối cảnh có thể mô tả ngắn, các phương án tương đối rõ và không cần quyết định ngay trong vài phút. Giữ câu hỏi tại tác vụ liên quan, rồi dùng kênh nhóm để dẫn đến đúng nơi cần phản hồi.

Một nguồn chính giúp tránh việc thiết kế chốt ở cuộc họp, kỹ thuật chốt trong tin nhắn riêng và kiểm thử dùng tài liệu cũ. Tin nhắn chat có thể là nơi thảo luận, nhưng kết luận cần quay lại nơi nhóm quản lý yêu cầu hoặc quyết định. Có thể đối chiếu cách giữ một nguồn thông tin chính trong [GitLab Communication](https://handbook.gitlab.com/handbook/communication/).

### Chuyển sang trao đổi trực tiếp khi cần

Nên cân nhắc một cuộc trao đổi ngắn nếu:

- Hai vòng hỏi đáp vẫn chưa thống nhất được điều đang hỏi.
- Có xung đột giữa mục tiêu người dùng, ràng buộc kỹ thuật và thiết kế.
- Cần nhiều vai trò xem cùng một trạng thái hoặc sơ đồ.
- Chi phí chờ vượt rõ rệt chi phí ngắt quãng những người cần tham gia.

Không nhất thiết phải mời toàn bộ nhóm. Người phụ trách gửi trước câu hỏi, lựa chọn và quyết định cần có. Cuộc trao đổi có thể giới hạn thời lượng, chẳng hạn 15 phút trong tình huống minh họa, rồi kết thúc bằng một trong ba kết quả:

1. Có quyết định, người ghi và người cập nhật yêu cầu.
2. Cần kiểm chứng có giới hạn: câu hỏi kiểm chứng, người làm và mốc trả kết quả.
3. Chưa thống nhất: nêu rõ điểm bất đồng và chuyển đến đúng người có quyền quyết định.

Sau cuộc trao đổi, ghi kết luận. Không dùng “mọi người đã nghe rồi” thay cho việc cập nhật thông tin dùng để xây dựng và kiểm thử.

### Gom câu hỏi nhưng không gom cả rủi ro

Lượt làm rõ định kỳ giúp nhóm giảm các lần gián đoạn. Tuy nhiên, không giữ một câu hỏi đang chặn tích hợp đến cuối tuần chỉ vì “đến lịch mới họp”. Cần có lối đi nhanh cho trường hợp chặn thật sự, đồng thời tránh gắn nhãn khẩn cho mọi chi tiết.

## 7. Quyết định khi chưa có đủ thông tin

Không phải khoảng trống nào cũng cần chờ một nghiên cứu lớn. Nhưng đi tiếp với giả định phải là lựa chọn có kiểm soát, không phải cách che giấu việc chưa được trả lời.

### Cây quyết định đơn giản

```text
Có quyết định hoặc nguyên tắc hiện hành áp dụng được không?
  Có -> Dẫn nguồn, kiểm tra đúng điều kiện, ghi cách áp dụng.
  Không -> Lựa chọn có ảnh hưởng lớn hoặc khó đảo ngược không?
              Có -> Chờ người có thẩm quyền hoặc kiểm chứng cần thiết.
              Không -> Có phạm vi ủy quyền và cách sửa lại ít tốn kém không?
                           Có -> Đề xuất giả định tạm, ghi giới hạn và mốc xem lại.
                           Không -> Xin quyết định, tiếp tục phần độc lập an toàn.
```

### Khi có thể dùng giả định tạm

Một lựa chọn thường phù hợp hơn để xử lý trong phạm vi được ủy quyền nếu tác động hẹp, dễ quan sát, dễ sửa và không làm thay đổi cam kết quan trọng. Ví dụ, nhóm có thể cho phép người thiết kế chọn một câu hướng dẫn trong bản mẫu nội bộ, miễn nội dung cuối được kiểm tra trước phát hành.

Ghi rõ:

- Giả định đang dùng và căn cứ.
- Phần việc nào được phép tiếp tục.
- Người có quyền cho phép áp dụng giả định.
- Điều kiện làm giả định không còn hợp lệ.
- Mốc xem lại và cách thay đổi nếu kết quả kiểm chứng khác đi.

Không áp dụng quy tắc “quá hạn không trả lời nghĩa là đồng ý” trừ khi tổ chức đã thống nhất rõ cơ chế này cho đúng loại quyết định và đúng người có quyền. Ngay cả khi có cơ chế đó, không mở rộng sang các quyết định rủi ro ngoài phạm vi được phép.

### Khi không nên đoán

Các vấn đề như quyền truy cập, thông tin nhạy cảm, xóa dữ liệu khó phục hồi, thu tiền hoặc cam kết bên ngoài cần người có thẩm quyền đánh giá theo quy trình tương ứng. Một cờ bật/tắt tính năng không tự biến một lựa chọn nguy hiểm thành an toàn: phải biết ai có thể bị ảnh hưởng trước khi tắt, dữ liệu đã ghi có thể thu hồi không và ai được phép kích hoạt.

Khi đang chờ, nhóm vẫn có thể làm các phần độc lập như chuẩn bị dữ liệu thử nghiệm giả, viết kiểm thử cho những hành vi đã rõ hoặc hoàn thiện nhánh khác. Đừng triển khai sâu cả hai phương án chỉ để giữ mọi người bận nếu việc đó tạo nhiều công sức bỏ đi.

## 8. Chuyển cấp mà không đổ lỗi

Chuyển cấp là đưa vấn đề đến nơi có đủ thẩm quyền hoặc nguồn lực, không phải gửi tên người trả lời chậm cho nhiều cấp quản lý.

Một thông báo chuyển cấp nên có:

```text
Quyết định đang cần:
Người hiện phụ trách và các bước đã thử:
Công việc hoặc mốc bị ảnh hưởng:
Hạn quyết định thực tế:
Các phương án còn khả thi và đánh đổi:
Đề xuất cần người nhận hỗ trợ:
Mốc cập nhật tiếp theo:
```

Ví dụ: “Q-33 chưa có người xác nhận phạm vi hiển thị email người được mời. Nhánh giao diện danh sách lời mời đang dừng ở phần này; bộ kiểm thử dự kiến bắt đầu 14:00. Nhóm đã hỏi đầu mối quyền truy cập lúc 09:35 và chưa có mốc trả lời. Cần giúp chỉ định người có thẩm quyền trước 11:00. Nếu chưa xác nhận, đề xuất tách danh sách này khỏi đợt giao nội bộ, giữ nguyên phần đã được duyệt.”

Đề xuất tách phạm vi chưa phải quyết định đã có hiệu lực. Người có quyền vẫn phải chấp thuận ảnh hưởng đến kế hoạch. Nếu việc chậm xuất phát từ thiếu dữ liệu chứ không phải thiếu người, chuyển cấp cần tập trung vào nguồn lực kiểm chứng, không chỉ thúc “chốt nhanh”.

## 9. Đóng vòng bằng một bản ghi quyết định đủ dùng

Câu trả lời “chọn A” thường chưa đủ. Sau một tuần, nhóm có thể không nhớ A là gì, tại sao chọn và áp dụng cho trường hợp nào.

### Mẫu bản ghi

```text
Mã câu hỏi:
Quyết định:
Phạm vi áp dụng và trường hợp không áp dụng:
Lý do, bằng chứng và đánh đổi chính:
Người quyết định, thời điểm:
Trạng thái: chính thức hoặc tạm thời
Nếu tạm thời: hạn xem lại và điều kiện kết thúc
Yêu cầu, thiết kế hoặc tiêu chí chấp nhận cần cập nhật:
Công việc phát sinh, người phụ trách và mốc xử lý:
Người thực hiện đã xác nhận đủ rõ để tiếp tục:
```

Bản ghi cần ngắn tương xứng với quyết định. Một thay đổi câu chữ không cần tài liệu nhiều trang; quyết định ảnh hưởng nhiều nhóm cần dấu vết đầy đủ hơn.

### Chuyển quyết định thành tiêu chí kiểm chứng

Với Q-31, tiêu chí chấp nhận minh họa có thể là:

```text
Cho trước: quản trị viên đang mời người vào dự án P;
           email nhập vào thuộc một thành viên hiện hữu của P.
Khi: quản trị viên gửi yêu cầu mời.
Thì: không tạo lời mời mới và không gửi thêm thư mời;
     hiển thị thông báo người này đã là thành viên của dự án;
     người quản trị có thể sửa email để tiếp tục.
```

Tiêu chí này chỉ bao phủ thành viên hiện hữu. Trường hợp email đã có lời mời đang chờ cần quyết định riêng nếu yêu cầu chưa có, không được suy ra là hành vi giống nhau.

Người kiểm thử dùng tiêu chí mới để bổ sung trường hợp kiểm thử. Người triển khai xác nhận không còn điểm mơ hồ cần thiết để tiếp tục. Nếu phát hiện quyết định mới mâu thuẫn với quyết định cũ, liên kết bản thay thế và chỉ rõ phiên bản có hiệu lực; không xóa dấu vết để người đọc tưởng từ đầu đã thống nhất như vậy.

## 10. Ví dụ hoàn chỉnh: phát triển luồng mời cộng tác viên

Một nhóm đang làm chức năng mời cộng tác viên vào dự án. Mục tiêu là giúp quản trị viên thêm đúng người mà không tạo lời mời lặp hay để lộ thông tin cho người không có quyền. Nhóm có PM, thiết kế, kỹ thuật, kiểm thử và một đầu mối phụ trách quyền truy cập. Tất cả mốc dưới đây thuộc cùng một buổi sáng làm việc, cùng múi giờ, không có giờ nghỉ.

| Mã | Nêu lúc | Câu hỏi | Phân loại | Người phụ trách xử lý | Phản hồi đầu | Đóng lúc |
|---|---|---|---|---|---|---|
| Q-31 | 09:00 | Email đã là thành viên thì hiển thị gì và có tạo lời mời không? | Chặn một phần | PM | 09:05 | 09:25 |
| Q-32 | 09:10 | Câu hướng dẫn trên màn hình xác nhận dùng bản nào? | Không chặn ngay | Thiết kế | 09:20 | 10:10 |
| Q-33 | 09:20 | Vai trò nào được thấy email trong danh sách lời mời đang chờ? | Chặn phần quyền và hiển thị dữ liệu | Đầu mối kỹ thuật điều phối với chủ sở hữu quyền truy cập | 09:35 | 11:20 |

### Diễn biến xử lý

**Q-31:** PM kiểm tra ý định sản phẩm, trao đổi với kỹ thuật về tính khả thi và thống nhất không tạo lời mời mới cho thành viên hiện hữu. Tiêu chí chấp nhận được cập nhật. Kiểm thử xác nhận hiểu rõ cách kiểm tra lúc 09:25 nên câu hỏi được đóng.

**Q-32:** Nhóm cho phép dùng câu hướng dẫn tạm trong bản nội bộ theo phạm vi đã giao cho thiết kế. Việc xây dựng không bị dừng. Thiết kế chốt câu cuối, cập nhật bản thiết kế và thông báo cho người triển khai trước khi đóng lúc 10:10. “Không chặn” không có nghĩa là được quên nội dung cuối trước phát hành.

**Q-33:** Kỹ thuật tiếp tục phần gửi lời mời đã rõ, nhưng không tích hợp phần hiển thị email chưa có quyết định quyền truy cập. Người phụ trách liên hệ đúng chủ sở hữu, bổ sung ví dụ các vai trò và tác động của từng phương án. Đến 11:20, quy tắc được người có thẩm quyền xác nhận, cập nhật vào yêu cầu và các ca kiểm thử quyền. Người triển khai xác nhận đủ rõ nên câu hỏi được đóng. Không dùng việc câu hỏi quá hạn làm lý do tự mở quyền rộng hơn.

### Sản phẩm đầu ra: gói quyết định chuyển được cho triển khai

Để hoàn tất ví dụ, giả định chủ sở hữu quyền truy cập của sản phẩm mẫu đã chọn quy tắc: **chỉ quản trị viên dự án được xem danh sách lời mời đang chờ và email trong danh sách**. Đây là quyết định giả định trong bài, không phải quy tắc áp dụng cho mọi sản phẩm. Gói bàn giao được ghi tại tác vụ INV-42 và mục yêu cầu “Gửi lời mời”, gồm:

| Bản ghi | Quyết định có hiệu lực và giới hạn | Người quyết định / xác nhận đóng | Dấu vết đầu ra |
|---|---|---|---|
| D-31, từ Q-31 | Với quản trị viên đang có quyền mời: email đã là thành viên của đúng dự án thì không tạo lời mời, không gửi thư; báo “Người này đã là thành viên của dự án” và cho sửa email. Không suy rộng sang lời mời đang chờ. | PM quyết định hành vi; kỹ thuật xác nhận khả thi; kiểm thử và người triển khai xác nhận đủ rõ, đóng lúc 09:25. | Tiêu chí AC-31 bên dưới; ca kiểm thử thành viên hiện hữu trong INV-42. |
| D-32, từ Q-32 | Câu hướng dẫn cuối là “Kiểm tra email người được mời trước khi xác nhận”. Chỉ thay nội dung hướng dẫn, không thêm quyền hay hành vi. | Thiết kế quyết định trong ủy quyền; người triển khai xác nhận đủ rõ, đóng lúc 10:10. | Bản thiết kế màn hình xác nhận được cập nhật; bỏ câu tạm trước phát hành. |
| D-33, từ Q-33 | Chỉ quản trị viên của dự án P được xem danh sách lời mời đang chờ của P và email tương ứng. Thành viên thường, người ngoài dự án và người mất quyền đều bị từ chối. | Chủ sở hữu quyền truy cập xác nhận quy tắc; kỹ thuật điều phối cập nhật; kiểm thử và người triển khai xác nhận đủ rõ, đóng lúc 11:20. | Bảng quyết định và AC-33 bên dưới; yêu cầu kiểm tra quyền ở phía xử lý, không chỉ ẩn nút. |

**Bảng quyết định của D-33:** các dòng được xét theo quyền hiện tại ở thời điểm xử lý yêu cầu, dùng email giả khi kiểm thử.

| Điều kiện người yêu cầu | Cho xem danh sách của P? | Email của người được mời có được trả về? | Kết quả kiểm chứng |
|---|---|---|---|
| Đang là quản trị viên của P | Có | Có, chỉ trong danh sách của P | Hiển thị danh sách đúng dự án. |
| Là thành viên thường của P | Không | Không | Bị từ chối; không có email trong dữ liệu trả về. |
| Không thuộc P hoặc là quản trị viên của dự án khác | Không | Không | Không suy quyền từ dự án khác; không có dữ liệu của P. |
| Đã mở màn hình khi còn quyền nhưng bị thu hồi trước yêu cầu lấy danh sách tiếp theo | Không | Không trong phản hồi mới | Từ chối yêu cầu mới và xóa nội dung danh sách đang hiển thị khi ứng dụng nhận kết quả mất quyền. |

**Tiêu chí chấp nhận của gói bàn giao:**

```text
AC-31 — Thành viên hiện hữu
Cho trước: quản trị viên có quyền mời trong P; email nhập thuộc thành viên của P.
Khi: gửi lời mời cho email đó.
Thì: không tạo lời mời mới và không gửi thư mời mới; hiện thông báo D-31;
     vẫn sửa được email để thực hiện lần mời khác.

AC-33.1 — Đúng quyền, đúng dự án
Cho trước: người yêu cầu hiện là quản trị viên P; P có một lời mời đang chờ.
Khi: yêu cầu danh sách lời mời của P.
Thì: nhận danh sách và email theo D-33; không kèm lời mời của dự án khác.

AC-33.2 — Ngoại lệ mất quyền giữa hai thao tác
Cho trước: người dùng đã mở màn hình khi còn quyền quản trị P;
           quyền bị thu hồi trước yêu cầu lấy danh sách tiếp theo.
Khi: yêu cầu danh sách của P được xử lý.
Thì: yêu cầu bị từ chối và không trả email; ứng dụng xóa danh sách đang hiện
     khi nhận kết quả mất quyền, thông báo không còn quyền truy cập.

AC-33.3 — Gọi trực tiếp không qua giao diện
Cho trước: thành viên thường P hoặc quản trị viên của một dự án khác.
Khi: yêu cầu trực tiếp danh sách lời mời của P.
Thì: vẫn bị từ chối và không nhận email, dù giao diện đã ẩn đường dẫn.
```

Quy tắc trên không hứa thu hồi được dữ liệu mà người dùng đã xem hợp lệ trước đó; nó kiểm soát các lần truy cập tiếp theo và trạng thái giao diện sau khi biết mất quyền. Nếu tổ chức yêu cầu thu hồi phiên đang hoạt động tức thời, đó là một yêu cầu bổ sung cần đánh giá riêng, không được tự coi là đã giải quyết.

Với email có lời mời đang chờ, gói này **chưa quyết định** gửi lại hay thời hạn hiệu lực. Nếu nhánh đó thuộc phạm vi giao, phải ghi câu hỏi riêng và giữ chặn nhánh đó đến khi đủ quyết định; không dùng D-31 để tự chọn hành vi. Q-31 có thể đóng vì câu hỏi của nó chỉ nói về thành viên hiện hữu, không có nghĩa toàn bộ INV-42 đã đủ điều kiện phát hành.

### Ba điểm phân tích thiết kế

1. **Tách người điều phối khỏi người quyết định:** kỹ thuật giữ Q-33 đến khi đóng nhưng không tự cấp quyền. Cách này tránh cả việc chờ PM sai chỗ lẫn việc người điều phối vượt thẩm quyền.
2. **Biến lời chốt thành điều kiện kiểm chứng:** bảng quyết định và AC kiểm tra cả dữ liệu trả về, không chỉ giao diện. Vì vậy nhóm phát hiện được trường hợp ẩn nút nhưng vẫn lộ email khi gọi trực tiếp.
3. **Đóng trong phạm vi rõ ràng:** D-31 không “giải quyết hộ” lời mời đang chờ; D-33 có nhánh mất quyền. Giới hạn này ngăn tốc độ đóng câu hỏi che khuất phần chưa biết và giảm nguy cơ làm lại.

### Điều rút ra

Ba câu hỏi có mức độ ảnh hưởng khác nhau. Q-33 không nhất thiết cần người phản hồi đầu tiên là PM; nó cần người có đủ thẩm quyền về quyền truy cập. Q-32 có thể đợi một lượt xử lý mà không giữ chân kỹ sư. Q-31 cần chốt hành vi nhanh, nhưng cách hiện thực vẫn thuộc nhóm kỹ thuật.

Nhóm cũng không coi ba lời trả lời trong chat là ba câu hỏi đã đóng. Mỗi câu đều kết thúc bằng thông tin được cập nhật và người thực hiện xác nhận tiếp nhận.

## 11. Đo thời gian chờ đúng đơn vị

Mục đích của đo lường là tìm điểm nghẽn, không xếp hạng ai nhắn tin nhanh hơn. Trước khi đo, nhóm cần thống nhất mốc mở, mốc phản hồi đầu, mốc đóng và lịch làm việc.

### Các thước đo cơ bản

| Thước đo | Cách tính hoặc cách ghi | Cần tránh |
|---|---|---|
| Thời gian phản hồi đầu | Từ khi nêu câu hỏi đủ điều kiện đến phản hồi có nội dung về tiếp nhận và hướng xử lý | Tính phản ứng emoji tự động là đã có hướng xử lý |
| Thời gian giải quyết | Từ khi nêu câu hỏi đến khi đóng vòng theo định nghĩa của nhóm | Dừng đồng hồ ngay khi có tin nhắn “đã chốt” nhưng yêu cầu chưa cập nhật |
| Tuổi câu hỏi đang mở | Thời gian từ lúc nêu đến thời điểm quan sát | Chỉ đo câu đã đóng và bỏ qua các câu mắc kẹt lâu nhất |
| Thời gian bị chặn thực tế | Tổng các khoảng người thực hiện không thể tiếp tục công việc liên quan vì thiếu quyết định | Cộng mọi thời gian câu hỏi mở thành giờ lao động bị mất |
| Tỷ lệ mở lại | Số câu đã đóng nhưng phải mở lại trong kỳ / số câu đã đóng trong kỳ | So sánh giữa các kỳ có quy tắc ghi nhận khác nhau |
| Mức gián đoạn | Số lượt chen ngang hoặc số cuộc trao đổi gấp để xử lý câu hỏi | Chỉ tối ưu thời gian phản hồi mà bỏ qua thời gian tập trung của nhóm |

Với tỷ lệ mở lại, cần quy ước cách tính nếu một câu bị mở lại nhiều lần, chẳng hạn mỗi câu chỉ tính một lần trong kỳ. Với thời gian giải quyết, nên giữ cả mốc thời gian thực để truy vết và cách tính theo giờ làm việc nếu nhóm dùng cách đó.

### Tính từ tình huống

Thời gian phản hồi đầu của Q-31, Q-32, Q-33 lần lượt là **5, 10 và 15 phút**.

Thời gian giải quyết lần lượt là:

- Q-31: 09:25 − 09:00 = **25 phút**.
- Q-32: 10:10 − 09:10 = **60 phút**.
- Q-33: 11:20 − 09:20 = **120 phút**.

Trung bình thời gian giải quyết:

```text
(25 + 60 + 120) / 3 = 68,33 phút/câu hỏi
```

Trung vị là **60 phút**. Tổng **205 phút-câu hỏi** là tổng thời gian mở của các câu hỏi, không phải 205 phút công việc kỹ sư bị mất. Các khoảng có thể chồng nhau, Q-32 không chặn triển khai, và người thực hiện có thể làm phần việc khác trong lúc chờ.

Muốn đo giờ-người bị chặn, phải ghi các khoảng bị chặn theo từng người hoặc từng phần việc. Nếu một người đồng thời chờ hai câu hỏi trong cùng 30 phút thì khoảng đó chỉ tính một lần cho người ấy. Nếu hai người đều thực sự bị chặn trong 30 phút thì có thể ghi 60 phút-người, với định nghĩa đã công bố rõ. Chuyển sang công việc độc lập có ích làm giảm thời gian bị chặn trực tiếp, nhưng vẫn có thể phát sinh chi phí đổi ngữ cảnh hoặc chậm thời điểm hoàn tất.

Ba quan sát không đủ để kết luận xu hướng hay đặt ngưỡng phân vị cao đáng tin cậy. Khi có đủ dữ liệu qua nhiều chu kỳ, có thể xem phân bố, trung vị và các câu hỏi lâu nhất theo loại. Luôn đọc số liệu cùng mức độ rủi ro: một quyết định quyền truy cập có kiểm chứng không nên bị đánh giá như một lần chọn câu hướng dẫn.

### Cách dùng số liệu để cải thiện

- Phản hồi đầu chậm, sau đó giải quyết nhanh: xem lại kênh tiếp nhận, lịch hiện diện và người thay thế.
- Phản hồi đầu nhanh nhưng đóng rất chậm: xem lại quyền quyết định, dữ kiện đầu vào hoặc phụ thuộc bên ngoài.
- Nhiều câu phải hỏi lại: xem mẫu câu hỏi và chất lượng bối cảnh.
- Nhiều câu mở lại: xem tiêu chí đóng, cách ghi quyết định và việc xác nhận hiểu.
- Nhiều câu giống nhau: bổ sung nguyên tắc hoặc ví dụ vào yêu cầu dùng chung.
- Thời gian trả lời giảm nhưng cuộc họp gấp tăng: kiểm tra xem nhóm có đang đánh đổi quá nhiều thời gian tập trung hay không.

Các dấu hiệu này gợi ý nơi điều tra, không tự chứng minh nguyên nhân. Có thể chọn một cải tiến nhỏ để thử trong một chu kỳ, rồi xem cả tốc độ, mức làm lại và phản hồi của nhóm.

## 12. Ngăn câu hỏi lặp lại mà không cố viết trước mọi thứ

Trước khi phát triển, nhóm nên đi qua luồng chính và vài tình huống dễ gây hiểu khác nhau: dữ liệu trống, dữ liệu lặp, mất quyền, lỗi, thao tác lặp và điều kiện kết thúc. Đây là việc làm rõ rủi ro, không phải yêu cầu mọi tác vụ phải có tài liệu hoàn hảo mới được bắt đầu.

Khi câu hỏi xuất hiện, xử lý ở hai tầng:

1. **Tầng công việc hiện tại:** trả lời đủ để nhóm tiếp tục an toàn.
2. **Tầng học hỏi:** nếu câu hỏi cho thấy một mẫu lặp, bổ sung nguyên tắc, ví dụ hoặc cách phân quyền để lần sau không phải xin cùng một quyết định.

Ví dụ, sau nhiều câu hỏi về mời người dùng, nhóm có thể thống nhất một bảng hành vi cho ba trạng thái “chưa có lời mời”, “đang chờ” và “đã là thành viên”. Bảng này chỉ có giá trị khi đúng phạm vi và được chủ sở hữu phê duyệt; không suy rộng sang mọi sản phẩm hay mọi loại quyền.

Không cần họp hồi cứu riêng cho từng câu hỏi nhỏ. Trong buổi xem lại công việc, chọn một vài câu chờ lâu hoặc bị mở lại để hỏi: thiếu dữ kiện, thiếu quyền quyết định, sai kênh, quá nhiều việc cùng lúc hay phụ thuộc chưa có người giữ? Cải tiến nên xử lý nguyên nhân có bằng chứng thay vì thêm một tầng phê duyệt cho mọi câu hỏi.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Gửi “chốt giúp” nhưng không có phương án hoặc ảnh hưởng | Người nhận mất thời gian khôi phục bối cảnh | Nêu hành vi cần quyết định, đề xuất và mốc cần có |
| Gắn mọi câu hỏi là khẩn | Tín hiệu chặn thật bị chìm, nhóm liên tục bị gián đoạn | Phân loại theo rủi ro và phần công việc thực sự bị chặn |
| Mọi quyết định đều đợi PM | PM trở thành hàng đợi, chuyên môn khác bị giảm quyền chủ động | Làm rõ phạm vi quyết định và người thay thế |
| Chốt hành vi ở tin nhắn riêng | Những người khác dùng yêu cầu cũ | Ghi kết luận ở nguồn chính và dẫn lại cho người bị ảnh hưởng |
| Đổi phạm vi trong lúc trả lời một chi tiết | Kế hoạch và khối lượng kiểm thử thay đổi âm thầm | Tách đề xuất thay đổi, đánh giá tác động rồi xin quyết định |
| Chờ thụ động nhưng không có mốc cập nhật | Không ai biết khi nào cần can thiệp | Mỗi trạng thái chờ phải có người, nội dung và mốc tiếp theo |
| Tự đoán quyền hoặc dữ liệu vì hạn sắp tới | Có thể tạo hậu quả khó đảo ngược | Giữ chặn đúng phần rủi ro, chuyển cấp, làm phần độc lập |
| Đóng ngay khi đã gửi câu trả lời | Câu hỏi quay lại vì chưa đủ rõ hoặc chưa cập nhật | Xác nhận tiếp nhận, sửa tiêu chí và ghi công việc phát sinh |
| Tối ưu tốc độ bằng cách nhắn liên tục | Thời gian chờ của một người giảm nhưng cả nhóm mất tập trung | Dùng lượt xử lý và lối đi nhanh có tiêu chí rõ |

## Bài thực hành

Năm bài sau độc lập, không cộng dồn thành một sự cố. Các mốc trong từng bài cùng múi giờ; dữ liệu và quyết định của ví dụ hoàn chỉnh không tự động có hiệu lực trong bài tập.

### Bài 1 — Đóng câu hỏi trong phạm vi đã ủy quyền

**Đầu vào:** lúc 10:20, thiết kế hỏi nên dùng “Mời thành viên” hay “Mời cộng tác viên” trên một nút. Bộ từ vựng hiện hành dùng “cộng tác viên” cho người được thêm vào dự án. Thiết kế đã được giao quyền chọn thuật ngữ nếu không thay đổi quyền hay hành vi. Buổi kiểm thử tích hợp bắt đầu 15:00 hôm nay.

**Yêu cầu đầu ra:** phân loại câu hỏi và mức chặn; chỉ định người giữ việc, người quyết định; viết trình tự đóng trong tối đa bốn bước. Nêu một điều kiện khiến câu hỏi phải được mở lại thay vì tự quyết.

### Bài 2 — Viết câu hỏi quyết định hành vi sản phẩm

**Đầu vào:** lúc 10:00, kỹ sư hỏi: “Email đã có lời mời đang chờ thì sao?”. Tiêu chí hiện chỉ mô tả email mới; nhánh thành viên hiện hữu đã rõ và có thể tiếp tục. PM có quyền quyết định hành vi lời mời; kỹ thuật quyết định cách hiện thực. Kiểm thử tích hợp bắt đầu 15:00. Nhóm chưa có dữ kiện đã duyệt về thời hạn hiệu lực hoặc giới hạn gửi lại.

**Yêu cầu đầu ra:** phân loại và giao vai trò; viết câu hỏi có bối cảnh, hai phương án cùng hệ quả, đề xuất, phần bị chặn và mốc cần quyết định. Mốc tự chọn phải ghi là đề nghị cần xác nhận. Liệt kê các điều kiện để đóng, không tự gán số ngày hiệu lực hay giới hạn gửi lại.

### Bài 3 — Giữ chặn đúng nhánh rủi ro

**Đầu vào:** lúc 10:10, kiểm thử phát hiện đặc tả chưa nói thành viên thường có được xem toàn bộ email người được mời không. Chưa có quy tắc quyền được duyệt; chủ sở hữu quyền truy cập có mặt lúc 11:00. Phần giao diện danh sách đang chờ, nhưng ca kiểm thử email mới đã có tiêu chí. Kiểm thử tích hợp bắt đầu 15:00 hôm nay. Nhóm làm việc 09:00–12:00 và 13:00–17:00.

**Yêu cầu đầu ra:** viết kế hoạch trước và sau 11:00, chỉ rõ người giữ việc và người có quyền quyết định. Nêu điều kiện để bắt đầu kiểm thử nhánh quyền và phương án nếu chưa đủ quyết định trước mốc cần thiết; không dùng việc ẩn email bằng giao diện làm phương án cấp quyền tạm.

### Bài 4 — Tính thời gian chờ không đếm trùng

**Đầu vào:** ba câu hỏi có thời gian giải quyết 20, 50 và 110 phút. Một kỹ sư bị chặn bởi hai câu hỏi đồng thời trong cùng 40 phút, không có công việc độc lập có ích trong khoảng này. Không có dữ liệu về các khoảng bị chặn khác.

**Yêu cầu đầu ra:** tính trung bình, trung vị, tổng thời gian mở câu hỏi và thời gian bị chặn đã quan sát của kỹ sư, kèm đơn vị. Nêu một kết luận không được rút ra từ tập dữ liệu nhỏ này và một dữ kiện cần thu thập thêm để cải thiện luồng xử lý.

### Bài 5 — Thiết kế bàn giao qua ngày nghỉ

**Đầu vào:** câu hỏi Q-80 được nêu đủ bối cảnh lúc 16:50 thứ Sáu. Nhóm chỉ làm việc thứ Hai đến thứ Sáu, 09:00–12:00 và 13:00–17:00, cùng múi giờ, không có ngày lễ. Cam kết xác nhận tiếp nhận là 30 phút làm việc, không phải cam kết có quyết định. Q-80 thiếu quy tắc quyền cho chức năng xuất danh sách; người quyết định vắng đến 10:00 thứ Hai và chưa giao quyền cho người thay thế. Tích hợp phần liên quan dự kiến 09:30 thứ Hai; các phần không liên quan vẫn làm được. Người điều phối còn làm việc đến 17:00 thứ Sáu.

**Yêu cầu đầu ra:** tính hạn tiếp nhận muộn nhất; viết bản bàn giao với người giữ việc, phần đang chặn, mốc cập nhật và yêu cầu chuyển cấp cụ thể. Chỉ rõ việc nào phải làm ngay thứ Sáu, việc nào có thể tiếp tục và điều kiện để giữ hoặc đổi mốc tích hợp. Không mặc nhiên coi im lặng là đồng ý.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1:** Đây là làm rõ thuật ngữ trong phạm vi thiết kế đã được ủy quyền, không chặn ngay nếu chưa cần tích hợp. Thiết kế vừa giữ việc vừa quyết định; không cần thêm hàng đợi PM. Bốn bước: đối chiếu bộ từ vựng → chọn “Mời cộng tác viên” → cập nhật bản thiết kế và thông báo người triển khai → nhận xác nhận đủ rõ trước khi đóng. Nếu thuật ngữ thực chất biểu thị một vai trò có quyền khác, phải mở lại để người có thẩm quyền làm rõ, vì ủy quyền chọn từ không bao gồm thay đổi quyền.

**Bài 2:** Đây là thiếu quyết định sản phẩm, chặn một phần. PM có thể giữ việc và quyết định hành vi; tham vấn kỹ thuật về khả thi, thiết kế về phản hồi cho người dùng. Câu hỏi mẫu:

> Q-MOI-CHO: tiêu chí mời vào dự án chỉ có email mới, chưa có email đang có lời mời chờ. Mục tiêu là tránh gửi lặp nhưng giúp quản trị viên biết bước tiếp theo. Phương án A: báo đang có lời mời, không gửi thêm; ít thao tác lặp nhưng không giúp người chưa nhận được thư. Phương án B: có hành vi gửi lại được kiểm soát; hỗ trợ nhận lại thư nhưng cần quyết định điều kiện và giới hạn. Đề xuất A cho nhánh đang làm để không tự mở thêm hành vi; nhờ PM chấp thuận hoặc chọn hướng khác. Nhánh đang chờ bị chặn, nhánh thành viên hiện hữu vẫn làm được. Đề nghị có quyết định trước 13:30 để cập nhật tiêu chí trước kiểm thử 15:00; nhờ PM xác nhận mốc này. Chưa có dữ kiện được duyệt về thời hạn hiệu lực và giới hạn gửi lại, cần xác minh nếu quyết định phụ thuộc chúng. PM phụ trách kết luận, kỹ thuật đề xuất cách hiện thực.

Muốn đóng phải có quyết định chính thức trong phạm vi, ghi rõ giới hạn, cập nhật yêu cầu và ca kiểm thử, người triển khai xác nhận đủ rõ; công việc gửi lại nếu chưa làm phải có nơi theo dõi. Nếu cần dữ kiện về hiệu lực mới quyết định được thì ghi người kiểm chứng và mốc tiếp theo, giữ câu hỏi mở thay vì tự bịa số ngày. Mốc 13:30 là đề xuất cho bài tập, không phải cam kết có sẵn.

**Bài 3:** Đây là thiếu quy tắc quyền và dữ liệu, chặn nhánh danh sách; không nhất thiết chặn cả tác vụ. Chỉ định một người điều phối kỹ thuật giữ việc; chủ sở hữu quyền truy cập quyết định. Trước 11:00, chuẩn bị bảng vai trò, loại dữ liệu, phương án và các ca biên bằng dữ liệu giả; tiếp tục kiểm thử nhánh email mới đã rõ. Hẹn mốc cập nhật lúc 11:00 và nêu nhu cầu kịp tích hợp. Sau khi người có thẩm quyền có mặt, xin quyết định, ghi nguồn chính, cập nhật tiêu chí và xác nhận cách kiểm thử quyền, kể cả gọi trực tiếp không qua giao diện. Nhánh quyền chỉ sẵn sàng kiểm thử theo yêu cầu đã chốt khi quy tắc được xác nhận, việc hiện thực tương ứng sẵn sàng và môi trường có dữ liệu giả phù hợp. Có thể chuẩn bị hoặc thử nghiệm thăm dò sớm hơn, nhưng không coi đó là nghiệm thu quyền. Nếu chưa kịp, báo tác động và xin người có quyền đổi phạm vi/lịch; giữ chặn nhánh rủi ro vì mốc 15:00 không tạo ra quyền phê duyệt.

**Bài 4:** Trung bình `(20 + 50 + 110) / 3 = 60 phút/câu hỏi`; trung vị `50 phút`; tổng `180 phút-câu hỏi`. Thời gian bị chặn đã quan sát của kỹ sư là `40 phút-người`, không phải `80 phút-người`, vì hai khoảng trùng hoàn toàn trên cùng người. Không thể nói cả nhóm mất 180 phút lao động hay khẳng định đã có xu hướng cải thiện từ ba quan sát. Nên thu thêm thời điểm bắt đầu/kết thúc bị chặn theo từng người, phần việc thay thế và loại câu hỏi; nhờ đó tách tuổi câu hỏi khỏi lao động thực sự không thể tiếp tục.

**Bài 5:** Thứ Sáu còn 10 phút làm việc, thứ Hai cần thêm 20 phút; hạn tiếp nhận muộn nhất là **09:20 thứ Hai**. Đó không phải lý do chờ đến 09:20 mới điều phối: đã biết mốc 09:30 xảy ra trước khi người quyết định trở lại 10:00, nên cần ghi nhận và chuyển cấp ngay thứ Sáu khi người điều phối còn làm việc.

| Trường bàn giao | Nội dung gợi ý |
|---|---|
| Người giữ việc | Người điều phối đang được chỉ định cho Q-80; nếu đổi ca thì người nhận bàn giao phải xác nhận, không chỉ gắn tên. |
| Quyết định và phần bị chặn | Quy tắc quyền xuất danh sách chưa có người thay thế có thẩm quyền; giữ chặn phần quyền và tích hợp chức năng này. |
| Việc còn làm được | Tiếp tục các phần không liên quan đã rõ; chuẩn bị bảng vai trò và ca kiểm thử bằng dữ liệu giả. |
| Yêu cầu chuyển cấp | Đề nghị cấp có thẩm quyền chỉ định người thay thế hợp lệ trước mốc tích hợp, hoặc phê duyệt đổi phạm vi/lịch; nêu rõ không yêu cầu bỏ qua quyền. |
| Mốc cập nhật | Đề nghị cập nhật 09:00 thứ Hai về người quyết định và tính khả thi của 09:30; việc đề nghị không tự tạo cam kết từ người vắng mặt. |
| Điều kiện giữ mốc | Có quyết định đúng thẩm quyền, cập nhật yêu cầu, hoàn tất hiện thực/kiểm thử cần thiết trước tích hợp; nếu không đủ, người có quyền phải quyết định đổi phạm vi/lịch. |

Không coi 09:30 là hạn phải chốt bằng mọi giá; không tiếp tục nhánh quyền chỉ vì hết thời gian phản hồi. Điều này tách cam kết tiếp nhận khỏi chất lượng và thẩm quyền của quyết định.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một phản hồi “đã nhận” có thể đúng cam kết phản hồi nhưng chưa đủ đóng câu hỏi?
2. Người giữ việc khác người quyết định ở trách nhiệm nào? Vì sao tách hai vai trò có thể giảm hàng đợi PM?
3. Khi nào nên rời luồng bình luận để trao đổi trực tiếp ngắn, và phải để lại đầu ra gì sau đó?
4. Vì sao có cờ bật/tắt tính năng vẫn chưa đủ để cho phép thử một giả định rủi ro với dữ liệu?
5. Thời gian phản hồi đầu giảm nhưng tỷ lệ mở lại và số cuộc họp gấp tăng gợi ý điều gì? Có thể kết luận ngay nguyên nhân không?
6. Điều gì làm một câu hỏi lặp lại trở thành cơ hội cải thiện yêu cầu dùng chung, thay vì lý do bắt mọi tác vụ phải chờ tài liệu hoàn hảo?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. “Đã nhận” chỉ xác nhận tiếp nhận. Đóng còn cần quyết định hoặc kết quả đủ dùng, cập nhật nguồn chính, người thực hiện xác nhận rõ và công việc phát sinh có nơi theo dõi; nếu thiếu, nhóm vẫn có thể xây hoặc kiểm thử theo cách hiểu cũ.
2. Người giữ việc điều phối, theo mốc, tìm đúng người và kéo đến khi đóng; người quyết định chọn phương án trong thẩm quyền và chịu trách nhiệm lựa chọn. Cho kỹ thuật hoặc thiết kế quyết định đúng phạm vi giúp tránh đẩy mọi câu hỏi về PM mà vẫn có đầu mối theo dõi.
3. Khi nhiều vòng hỏi đáp chưa thống nhất câu hỏi, có xung đột chuyên môn hoặc chi phí chờ đã lớn hơn chi phí ngắt quãng. Sau trao đổi phải ghi quyết định, hoặc việc kiểm chứng có người/mốc, hoặc điểm bất đồng cần chuyển cấp; nếu không, cuộc họp chỉ chuyển sự mơ hồ sang kênh khác.
4. Tắt tính năng không thu hồi được thông tin đã lộ hoặc tự hoàn tác dữ liệu đã ghi/xóa. Cần đánh giá phạm vi ảnh hưởng, thẩm quyền, khả năng đảo ngược và cách kiểm chứng; cờ chỉ là cơ chế kiểm soát bổ trợ.
5. Nhóm có thể đang trả lời vội hoặc đổi thời gian chờ lấy gián đoạn và làm lại, nhưng số liệu chưa chứng minh nguyên nhân. Cần đọc lại câu bị mở, loại/rủi ro câu hỏi, tiêu chí đóng và lịch làm việc trước khi chọn cải tiến.
6. Khi nhiều câu cho thấy cùng một khoảng trống có bằng chứng, nhóm bổ sung nguyên tắc hoặc ví dụ được duyệt vào nguồn chính trong đúng phạm vi. Xử lý trước phần công việc hiện tại và rủi ro thực tế; không biến một mẫu lặp thành tầng phê duyệt mới cho mọi tác vụ.

</details>

## Checklist nghiệm thu

- [ ] Câu hỏi nêu rõ hành vi hoặc quyết định còn thiếu, không chỉ ghi “chưa rõ yêu cầu”.
- [ ] Bối cảnh, phương án và tác động có đủ để người nhận ra quyết định; dữ liệu minh họa không lộ thông tin cá nhân thật không cần thiết.
- [ ] Người giữ việc và người quyết định đã được xác định riêng; thẩm quyền hoặc ủy quyền kiểm tra được.
- [ ] Nhánh bị chặn và phần độc lập được phép tiếp tục được ghi rõ, không dùng “không chặn” để bỏ qua quyền.
- [ ] Hạn tiếp nhận, hạn quyết định đề nghị và mốc cập nhật được phân biệt; lịch làm việc, ngày nghỉ và múi giờ đã rõ.
- [ ] Câu đang chờ ghi đủ chờ ai, chờ bằng chứng gì và khi nào xem lại; có đường chuyển cấp khi vượt quyền hoặc quá mốc.
- [ ] Quyết định có lý do, phạm vi, ngoại lệ và trạng thái chính thức/tạm thời; giả định tạm có hạn xem lại cùng người cho phép.
- [ ] Tiêu chí chấp nhận và ca kiểm thử đã cập nhật cả luồng chính lẫn trường hợp biên; vấn đề quyền được kiểm tra cả ở phía xử lý.
- [ ] Người triển khai và kiểm thử xác nhận đủ rõ trước khi đóng; việc còn thiếu có mục theo dõi chứ không bị giấu trong nhãn “đã chốt”.
- [ ] Số liệu thời gian dùng đúng đơn vị, tách giờ làm việc khỏi thời gian thực và không đếm trùng khoảng bị chặn của cùng người.

## Kết luận

Giảm thời gian chờ bắt đầu từ việc làm rõ quyết định đang thiếu, đặt câu hỏi đủ bối cảnh và đưa nó đến đúng người có thẩm quyền. Nhóm cần biết khi nào trao đổi bất đồng bộ, khi nào cần gặp nhanh, khi nào được đi tiếp với giả định và khi nào phải giữ chặn để bảo vệ người dùng.

Một câu hỏi chỉ thực sự hoàn tất khi câu trả lời đã trở thành thông tin có thể triển khai và kiểm thử, người liên quan đã tiếp nhận, và không còn phần việc phát sinh bị bỏ quên. Khi đo cả thời gian giải quyết, thời gian bị chặn và mức làm lại, PM có thể cải thiện dòng công việc mà vẫn giữ đúng mục tiêu giá trị và chất lượng sản phẩm.

## Tài liệu tham khảo

1. [GitLab Handbook — GitLab Communication](https://handbook.gitlab.com/handbook/communication/)
   - Tra cách ưu tiên trao đổi bất đồng bộ và đưa quyết định về một nguồn thông tin chính thay vì để chat/email thành nơi lưu kết luận duy nhất. Đây là thực hành của GitLab, cần điều chỉnh theo quy trình nhóm.
2. [Atlassian Team Playbook — DACI Decision-Making Framework](https://www.atlassian.com/team-playbook/plays/daci)
   - Tra cách tách vai trò điều phối quyết định, người phê duyệt, người đóng góp và người cần biết khi một câu hỏi liên quan nhiều chuyên môn. Không dùng khung này để tự thay đổi thẩm quyền tổ chức.
3. [Scrum Guides — The Scrum Guide 2020](https://scrumguides.org/scrum-guide.html)
   - Tra các mục Scrum Team, Developers và Product Owner để đối chiếu trách nhiệm giá trị sản phẩm, nhóm tự quản và làm rõ công việc. PM không mặc nhiên đồng nghĩa Product Owner; các mốc phản hồi và quy trình câu hỏi trong bài là thỏa thuận minh họa, không phải quy định của Scrum Guide.
