# Cá nhân hóa trải nghiệm và quản lý quyền kiểm soát của người dùng

> **Trọng tâm bài học:** Thiết kế cá nhân hóa giúp người dùng đạt giá trị lặp lại, đồng thời cho họ biết và thay đổi được điều sản phẩm đang dùng để phục vụ mình. **Nguyên tắc cốt lõi:** Lựa chọn chặn hoặc tắt đã có hiệu lực phải được tôn trọng trên đúng phạm vi đã hứa; chỉ mở rộng khi cả kết quả giữ chân lẫn các chỉ số bảo vệ đạt điều kiện đặt trước.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt cá nhân hóa tự động, phân khúc, tùy chỉnh và thích ứng theo ngữ cảnh.
- Viết giả thuyết cá nhân hóa gắn với một vấn đề giữ chân cụ thể.
- Chọn dữ liệu và mức độ tự động hóa phù hợp, kể cả khi chưa đủ dữ liệu.
- Thiết kế quyền xem, sửa, từ chối, tạm dừng và đặt lại trải nghiệm với phạm vi rõ ràng.
- Lập kế hoạch đo lường, thử nghiệm và ra mắt mà không đánh đổi quyền kiểm soát để lấy chỉ số tương tác.

Cá nhân hóa có thể giúp người dùng tìm thấy giá trị phù hợp nhanh hơn: bài học đúng trình độ, tính năng đúng công việc, nội dung phù hợp mục tiêu hiện tại. Nhưng nếu sản phẩm liên tục đoán sai, không giải thích được hoặc không chịu thay đổi khi người dùng phản đối, trải nghiệm có thể trở nên khó chịu hơn một danh sách chung dễ hiểu.

Trong quản lý sản phẩm, bài toán cần giải là: **giúp người dùng đạt mục tiêu tốt hơn và chủ động quay lại, trong khi vẫn hiểu và điều chỉnh được cách sản phẩm phục vụ mình**. Tăng lượt nhấp hoặc thời gian sử dụng chỉ là tín hiệu trung gian, không tự chứng minh giữ chân bền vững.

## 1. Bắt đầu từ giá trị cần giữ chân, không bắt đầu từ thuật toán

### 1.1. Chuỗi giả thuyết cần kiểm chứng

Một chuỗi lập luận có thể là:

```mermaid
flowchart TD
    A["Khó chọn bước tiếp theo phù hợp"] --> B["Gợi ý giảm công sức lựa chọn"]
    B --> C["Thực hiện hành động có giá trị"]
    C --> D["Nhận ra tiến bộ hoặc kết quả hữu ích"]
    D --> E["Có lý do quay lại ở chu kỳ tiếp theo"]
    B --> F{"Gợi ý sai hoặc người dùng từ chối?"}
    F -->|Có| G["Sửa mục tiêu, chặn hoặc dùng danh sách chung"]
    G --> C
    F -->|Không| C
```

Mỗi mũi tên là một giả thuyết. Gợi ý làm tăng lượt mở nhưng không giúp hoàn thành công việc có thể chỉ tạo thêm sự tò mò. Hoàn thành một nội dung dễ hơn cũng chưa chắc tạo ra tiến bộ dài hạn nếu sản phẩm tránh mọi nội dung khó nhưng cần thiết.

Ví dụ, một sản phẩm học kỹ năng muốn giảm tình trạng người học bỏ dở sau buổi đầu. Các nguyên nhân khác nhau đòi hỏi những cách xử lý khác nhau:

| Vấn đề quan sát được | Hướng xử lý ban đầu | Vai trò của cá nhân hóa |
|---|---|---|
| Người học không biết chọn bài nào trong thư viện lớn | Cho chọn mục tiêu và đề xuất một bước tiếp theo | Có thể hữu ích |
| Video thường xuyên không tải được | Sửa độ tin cậy của trải nghiệm học | Không giải quyết nguyên nhân chính |
| Người học đã hoàn thành nhu cầu ngắn hạn | Tìm hiểu nhu cầu tiếp theo hoặc chấp nhận kết thúc hành trình | Không nên ép quay lại bằng gợi ý lặp |
| Bài học không đáp ứng mục tiêu được quảng bá | Sửa nội dung, định vị hoặc kỳ vọng khi thu hút người dùng | Xếp hạng lại không đủ |

Một phương án mặc định tốt, có tìm kiếm và bộ lọc rõ ràng, là đối chứng cần có. Nếu người dùng đã tìm được điều cần thiết nhanh chóng, chi phí xây hệ thống cá nhân hóa có thể chưa đáng ưu tiên.

### 1.2. Hai loại giá trị phải cùng hiện diện

- **Giá trị từ sự phù hợp:** giảm số lựa chọn không liên quan, nhớ công việc đang làm, thích ứng với mục tiêu đã chọn.
- **Giá trị từ quyền chủ động:** có thể hiểu vì sao thấy một gợi ý, sửa mục tiêu, bỏ qua, trở về danh sách chung và thay đổi quyết định.

Người dùng chọn tắt cá nhân hóa nhưng tiếp tục sử dụng tốt sản phẩm vẫn là một kết quả có giá trị. Không nên xem mọi lần tắt là thất bại cần đảo ngược bằng thông báo hoặc lời mời bật lại liên tục.

## 2. Phân biệt các cơ chế thường bị gọi chung là cá nhân hóa

| Cơ chế | Ai quyết định sự khác biệt? | Ví dụ | Giới hạn cần hiểu |
|---|---|---|---|
| Phân khúc | Nhóm sản phẩm xác định quy tắc cho một nhóm | Người mới nhận hướng dẫn nhập môn | Những người cùng nhóm vẫn có nhu cầu khác nhau |
| Cá nhân hóa theo từng người | Hệ thống chọn hoặc xếp hạng dựa trên thông tin của cá nhân | Gợi ý bước tiếp theo từ mục tiêu và tiến độ | Có thể suy luận sai hoặc dùng tín hiệu đã cũ |
| Tùy chỉnh chủ động | Người dùng chọn trực tiếp | Ghim bảng điều khiển, chọn chủ đề, đặt lịch nhắc | Quá nhiều lựa chọn tạo công việc cấu hình |
| Thích ứng theo ngữ cảnh | Hệ thống phản ứng với tình huống hiện tại | Ưu tiên nội dung đã tải khi mất mạng | Ngữ cảnh nhất thời không phải sở thích lâu dài |

Các cơ chế có thể kết hợp. Một người học chủ động chọn mục tiêu, hệ thống xếp hạng các bài phù hợp, rồi người học tự chọn bài khác trong danh sách chung.

**Cá nhân hóa không bắt buộc dùng học máy.** Một tập quy tắc đơn giản như “tiếp tục bài đang dở” hoặc “chỉ gợi ý bài thuộc mục tiêu đã chọn và chưa hoàn thành” có thể đủ để kiểm chứng giá trị. Học máy chỉ đáng xem xét khi có nhu cầu, dữ liệu, nội dung và khả năng vận hành phù hợp.

Mức tự động hóa cũng là một quyết định sản phẩm:

1. **Gợi ý:** đưa ra phương án, người dùng tự quyết định.
2. **Chuẩn bị:** điền trước hoặc sắp xếp sẵn, người dùng có thể sửa trước khi áp dụng.
3. **Tự áp dụng trong phạm vi đã thống nhất:** thay đổi một phần trải nghiệm và cho phép kiểm tra, hoàn tác.

Một gợi ý đọc tiếp và một hành động tự gửi thông điệp ra bên ngoài không có cùng hậu quả. Khi hành động khó đảo ngược hoặc ảnh hưởng người khác, cần thiết kế cơ chế phê duyệt tương xứng, không lấy việc người dùng từng nhấp vào một nội dung làm sự cho phép chung.

## 3. Xác định cơ hội và viết giả thuyết sản phẩm

### 3.1. Thu thập bằng chứng cho đúng điểm đứt gãy

Kết hợp ba nguồn bằng chứng:

- **Hành vi:** người dùng dừng ở bước nào, tìm kiếm gì, có chuyển qua nhiều lựa chọn mà không hoàn thành không?
- **Lời giải thích:** khi được hỏi, họ thấy thiếu liên quan, quá khó, không tin gợi ý hay chỉ đang thiếu thời gian?
- **Khả năng cung cấp giá trị:** sản phẩm thực sự có đủ nội dung hoặc phương án tốt cho các nhu cầu đó không?

Không suy ra “người dùng không thích chủ đề này” chỉ từ việc họ không mở một thẻ. Có thể thẻ chưa xuất hiện trong vùng nhìn thấy, tiêu đề khó hiểu hoặc họ đang làm việc khác. Cũng cần phỏng vấn những người không dùng gợi ý và những người đã bỏ sản phẩm, thay vì chỉ hỏi nhóm tương tác nhiều.

Câu hỏi nghiên cứu hữu ích:

- Lần gần nhất bạn thấy gợi ý không phù hợp là khi nào?
- Bạn nghĩ sản phẩm dùng thông tin gì để đưa ra gợi ý đó?
- Khi chọn “ít nội dung như thế này hơn”, bạn mong điều gì thay đổi?
- Nếu thay đổi mục tiêu, bạn muốn những phần nào giữ nguyên và những phần nào thay đổi?
- Bạn sẽ dùng cách nào nếu không muốn sản phẩm tự xếp hạng cho mình?

### 3.2. Mẫu giả thuyết có thể kiểm chứng

```text
Với [nhóm người dùng và thời điểm trong hành trình],
vấn đề là [cản trở việc đạt giá trị].

Nếu [thay đổi trải nghiệm] dựa trên [tín hiệu cụ thể],
người dùng có thể [kết quả hữu ích] vì [cơ chế dự kiến].

Thành công được đánh giá bằng [chỉ số kết quả và cửa sổ thời gian].
Không chấp nhận đánh đổi [chỉ số bảo vệ hoặc vi phạm quyền kiểm soát].
Khi dữ liệu không đủ hoặc người dùng từ chối, dùng [phương án thay thế].
```

Ví dụ giả định:

> Với người học đã hoàn thành buổi đầu nhưng chưa biết học gì tiếp, đề xuất một bài kế tiếp theo mục tiêu họ tự chọn và tiến độ đã có có thể giảm công sức tìm kiếm. Giả thuyết thành công là tăng tỷ lệ quay lại thực hiện một hoạt động học có giá trị trong cửa sổ tuần thứ năm. Người học vẫn xem được toàn bộ thư viện, sửa mục tiêu và tắt việc dùng lịch sử để xếp hạng.

### 3.3. Ưu tiên cơ hội theo giá trị và khả năng kiểm soát

Trước khi đưa vào lộ trình, PM cùng thiết kế, kỹ thuật và dữ liệu đánh giá:

| Câu hỏi | Bằng chứng mong muốn |
|---|---|
| Vấn đề có đủ lớn không? | Quy mô nhóm gặp vấn đề và mức ảnh hưởng tới việc đạt giá trị |
| Thay đổi có liên quan tới giữ chân không? | Cơ chế rõ ràng, không chỉ kỳ vọng tăng lượt nhấp |
| Có đủ phương án phù hợp để chọn không? | Kiểm tra thư viện, hàng hóa hoặc tính năng thực có |
| Dữ liệu có đủ tin cậy và đúng mục đích không? | Nguồn, phạm vi sử dụng, độ mới, dữ liệu thiếu |
| Người dùng có sửa sai được không? | Các điều khiển và phương án thay thế có thể thực thi |
| Có đo được kết quả không? | Cohort, sự kiện, cửa sổ quan sát và đối chứng khả thi |
| Chi phí vận hành dài hạn là gì? | Theo dõi chất lượng, phản hồi, hỗ trợ và cập nhật quy tắc |

Không ưu tiên mô hình phức tạp chỉ vì đội có thể xây được. Một đề xuất rẻ để thử nhưng không có cách tôn trọng lựa chọn “không dùng dữ liệu này” chưa phải đề xuất sẵn sàng triển khai.

## 4. Chọn tín hiệu và quy tắc ra quyết định

### 4.1. Phân biệt điều người dùng nói với điều hệ thống đoán

| Loại tín hiệu | Ví dụ | Cách sử dụng thận trọng |
|---|---|---|
| Sở thích khai báo | Chọn “kỹ năng thuyết trình” | Cho xem và sửa; lưu rõ phạm vi và thời điểm cập nhật |
| Phản hồi trực tiếp về một gợi ý | “Bài này quá cơ bản” | Làm rõ tác động lên bài này, độ khó hay toàn bộ chủ đề |
| Hành vi ngầm định | Xem bài, lưu bài, bỏ qua | Xem là bằng chứng chưa chắc chắn, không phải cam kết |
| Ngữ cảnh phiên hiện tại | Đang tìm bài có thể học trong ít phút | Áp dụng cho phiên nếu chưa có lý do coi là dài hạn |
| Thông tin suy ra | Có vẻ quan tâm một chủ đề | Cho phép sửa, giảm ảnh hưởng khi cũ hoặc thiếu chắc chắn |

PAIR phân biệt phản hồi trực tiếp và tín hiệu hành vi, đồng thời lưu ý rằng tương tác với nội dung không luôn có nghĩa là muốn xem thêm nội dung tương tự. Đây là cơ sở để không đồng nhất lượt nhấp với sở thích chắc chắn. [Google PAIR: Feedback + Control](https://pair.withgoogle.com/guidebook-v2/chapter/feedback-controls/)

Ví dụ, người dùng mở nhiều bài nâng cao có thể đang tìm tài liệu cho đồng nghiệp. Nếu tự động chuyển toàn bộ lộ trình của họ sang nâng cao, sản phẩm đã suy luận vượt quá bằng chứng.

### 4.2. Lập hợp đồng cho từng tín hiệu

Với mỗi dữ liệu đầu vào, PM cần chốt cùng các bên liên quan:

- **Mục đích:** quyết định nào thực sự cần tín hiệu này?
- **Nguồn và độ tin cậy:** do người dùng chọn hay hệ thống suy ra?
- **Phạm vi:** một phiên, một hồ sơ, một tài khoản hay một không gian làm việc?
- **Độ mới:** khi nào cần hỏi lại, giảm trọng số hoặc ngừng dùng?
- **Quyền kiểm soát:** xem, sửa, loại trừ hoặc ngừng dùng bằng cách nào?
- **Vòng đời:** lưu bao lâu theo chính sách đã xác lập; xử lý thế nào khi đặt lại hoặc xóa?

Nếu không thể giải thích tại sao một dữ liệu cần thiết cho lợi ích đã hứa, hãy xem xét không thu thập hoặc không đưa nó vào quyết định.

### 4.3. Quy tắc ưu tiên khi tín hiệu xung đột

Một chính sách cho sản phẩm học tập giả định có thể là:

```text
Ràng buộc an toàn, quyền truy cập và phạm vi dữ liệu được phép dùng
    → Lựa chọn chặn hoặc tắt do người dùng đặt
    → Bộ lọc người dùng đang áp dụng trong phiên
    → Mục tiêu và sở thích người dùng đã xác nhận
    → Suy luận từ hành vi còn phù hợp
    → Thứ tự mặc định cho phần còn lại
```

Đây là chính sách minh họa, cần điều chỉnh cho từng sản phẩm. Điểm quan trọng là có thứ tự rõ ràng: một tín hiệu nhấp mới không tự động hủy lựa chọn chặn trước đó. Mục tiêu kinh doanh như tăng tỷ lệ chuyển đổi cũng không được lách một giới hạn mà giao diện đã hứa sẽ tôn trọng.

Phân biệt **ràng buộc cứng** với **sở thích mềm**:

- “Không gợi ý bài này nữa” phải được kiểm tra như một loại trừ đúng phạm vi đã công bố.
- “Ít chủ đề này hơn” có thể giảm thứ hạng, nhưng không hứa loại bỏ hoàn toàn.
- “Tôi chỉ có thời gian cho một bài ngắn hôm nay” có thể là điều kiện phiên, không nên sửa sở thích dài hạn một cách âm thầm.

### 4.4. Dữ liệu thiếu, dữ liệu cũ và hồ sơ dùng chung

**Người dùng mới:** cho lựa chọn mục tiêu ngắn gọn, cho phép bỏ qua và cung cấp danh sách chung chất lượng tốt. Không buộc họ trả lời hàng loạt câu hỏi trước khi thấy giá trị.

**Nội dung mới:** giữ cơ hội được khám phá; nội dung chưa có lượt tương tác không đồng nghĩa với kém phù hợp. Không để mọi đề xuất chỉ xoay quanh những mục đã phổ biến.

**Sở thích thay đổi:** có lối sửa mục tiêu và xử lý tín hiệu cũ. Khi người dùng chuyển mục tiêu, hỏi có muốn giữ tiến độ và sở thích khác không, thay vì gộp thành một thao tác đặt lại mơ hồ.

**Thiết bị hoặc tài khoản dùng chung:** tránh trộn hành vi của nhiều người vào một hồ sơ duy nhất mà không có cách quản lý. Có thể hỗ trợ hồ sơ riêng hoặc chế độ phiên không cập nhật sở thích, tùy nhu cầu đã kiểm chứng.

## 5. Thiết kế quyền kiểm soát có tác dụng thật

Một nút điều khiển cần trả lời đủ bốn câu hỏi: **thay đổi điều gì, ở đâu, khi nào và có thể đổi lại không?** Số lượng nút không phải thước đo quyền kiểm soát nếu người dùng không dự đoán được kết quả.

### 5.1. Ba lớp điều khiển

1. **Ngay tại kết quả:** giải thích, ẩn, báo sai, xem phương án khác.
2. **Ở cấp trải nghiệm:** sửa mục tiêu, điều chỉnh chủ đề, chọn chế độ danh sách, quản lý kênh và lịch nhắc.
3. **Ở cấp dữ liệu:** chọn việc dùng lịch sử cho mục đích cá nhân hóa, quản lý dữ liệu đầu vào, đặt lại hồ sơ gợi ý theo phạm vi đã nêu.

Không cần đưa mọi tùy chọn lên màn hình đầu tiên. Các điều khiển thường dùng nên xuất hiện đúng ngữ cảnh; phần nâng cao có thể nằm trong cài đặt nhưng phải tìm được bằng tên dễ hiểu.

### 5.2. Tách các ý định dễ bị gộp nhầm

| Thao tác | Ý định | Cam kết minh họa cần làm rõ |
|---|---|---|
| Ẩn mục này | Không muốn thấy một kết quả cụ thể | Ẩn khỏi khu vực gợi ý nào; còn tìm được khi chủ động tìm không? |
| Ít nội dung chủ đề này hơn | Giảm tần suất một nhóm nội dung | Giảm trong tương lai, không bảo đảm biến mất hoàn toàn |
| Không gợi ý chủ đề này | Loại trừ mạnh hơn | Phạm vi bề mặt và ngoại lệ nếu có phải hiển thị rõ |
| Không dùng lịch sử để gợi ý | Giới hạn một mục đích sử dụng dữ liệu | Không tiếp tục xếp hạng cá nhân bằng lịch sử đó; nói rõ trải nghiệm thay thế |
| Tạm dừng cập nhật sở thích | Không học thêm từ hành vi mới | Hồ sơ cũ còn được sử dụng hay không? Chọn và ghi rõ |
| Đặt lại hồ sơ gợi ý | Bắt đầu lại việc suy luận sở thích | Loại dữ liệu bị đặt lại, thời điểm áp dụng, dữ liệu nào còn giữ |
| Xóa lịch sử hoạt động | Quản lý bản ghi hoạt động | Không được mô tả như tương đương đặt lại nếu hệ thống còn dữ liệu suy ra riêng |
| Tắt lời nhắc học tập | Không nhận một loại thông điệp | Kênh nào bị tắt, có ảnh hưởng thông điệp dịch vụ khác không? |

Tắt cá nhân hóa không tự có nghĩa là xóa dữ liệu; xóa lịch sử cũng không tự bảo đảm mọi dữ liệu dẫn xuất đã được đặt lại. Các trạng thái này phải được thiết kế và mô tả riêng theo khả năng thực thi. Không hứa “không còn lưu gì” nếu chỉ ngừng dùng một nguồn cho một mục đích.

### 5.3. Giải thích để hành động được

Một lời giải thích tốt giúp người dùng quyết định có giữ hay thay đổi kết quả. Ví dụ, nếu hệ thống thực sự dựa trên mục tiêu người dùng đã chọn:

> Được gợi ý vì bạn chọn mục tiêu “Thuyết trình”. Đổi mục tiêu hoặc xem toàn bộ thư viện.

Không nên tạo một lý do có vẻ thuyết phục nhưng không phản ánh cách lựa chọn thực tế. Với danh sách phổ biến chung, hãy gọi đúng là danh sách phổ biến, không đặt nhãn “dành riêng cho bạn”.

PAIR đề xuất giải thích phạm vi dữ liệu dùng, việc cá nhân hóa áp dụng cho ai hoặc thiết bị nào, và khả năng loại bỏ hay đặt lại dữ liệu. Trong đặc tả sản phẩm, có thể chuyển ba khía cạnh này thành các câu hỏi mà màn hình giải thích phải trả lời. [Google PAIR: Explainability + Trust](https://pair.withgoogle.com/guidebook-v2/chapter/explainability-trust/)

### 5.4. Xác nhận đúng tác động, đúng thời điểm

Phân biệt phản hồi đã được ghi nhận với thay đổi đã được áp dụng:

- “Đã nhận phản hồi” chưa nói rằng kết quả tiếp theo sẽ đổi.
- “Đã ẩn bài này khỏi gợi ý” chỉ phù hợp khi hệ thống đã áp dụng việc ẩn.
- Nếu còn chờ đồng bộ, nêu rõ trạng thái và không báo thành công cho toàn tài khoản.

PAIR cũng nhấn mạnh việc thông báo phản hồi sẽ tác động thế nào và bao giờ, thay vì chỉ cảm ơn chung chung. [Google PAIR: Feedback + Control](https://pair.withgoogle.com/guidebook-v2/chapter/feedback-controls/)

Ví dụ lời xác nhận trong sản phẩm giả định:

```text
Đã ẩn bài này khỏi gợi ý của hồ sơ hiện tại.
Bạn vẫn có thể tìm bài trong thư viện.
[Hoàn tác]
```

Lời xác nhận trên chỉ được sử dụng nếu cả ba cam kết đều đúng. Nếu áp dụng trên nhiều thiết bị có độ trễ, phải bổ sung kỳ vọng đồng bộ phù hợp thay vì suy rộng từ việc màn hình hiện tại đã đổi.

## 6. Từ điều khiển trên giao diện đến cam kết toàn hành trình

### 6.1. Tính nhất quán giữa các bề mặt

Người dùng không nhất thiết phân biệt hệ thống xếp hạng trang chủ, email và thông báo. Nếu họ chặn một chủ đề ở trang chủ nhưng vẫn nhận gợi ý cùng chủ đề qua email, cách hiểu “đã chặn” có thể bị phá vỡ.

PM cần lập bản đồ bề mặt bị ảnh hưởng:

| Lựa chọn | Trang chủ | Tìm kiếm chủ động | Email/nhắc học | Thiết bị khác |
|---|---|---|---|---|
| Ẩn một bài khỏi gợi ý | Không xuất hiện lại trong phạm vi đã hứa | Có thể vẫn tìm thấy nếu đã giải thích | Theo chính sách phạm vi đã công bố | Áp dụng nếu lựa chọn thuộc tài khoản/hồ sơ |
| Tắt dùng lịch sử cho xếp hạng | Chuyển sang chế độ thay thế | Bộ lọc chủ động vẫn hoạt động | Không dùng lịch sử để chọn gợi ý cá nhân | Cùng chính sách sau khi đồng bộ |
| Tắt lời nhắc qua email | Không nhất thiết đổi nội dung trong ứng dụng | Không ảnh hưởng | Dừng đúng loại email đã chọn | Đồng bộ trạng thái của tài khoản |

Bảng là mẫu thiết kế, không phải mặc định áp dụng cho mọi sản phẩm. Nếu một lựa chọn chỉ có tác dụng ở một bề mặt, tên và giải thích phải thể hiện giới hạn đó.

### 6.2. Các tình huống lỗi phải có quyết định sản phẩm

- **Mất mạng khi lưu:** hiển thị đang chờ; có thể áp dụng cục bộ nhưng không khẳng định toàn tài khoản đã cập nhật.
- **Hai thiết bị thay đổi đồng thời:** xác định cách giải quyết xung đột và cách người dùng kiểm tra trạng thái có hiệu lực.
- **Bộ nhớ đệm còn danh sách cũ:** không chỉ lưu lựa chọn ở cài đặt; cần ngăn kết quả đã bị loại trừ xuất hiện lại sau thông báo thành công trong phạm vi cam kết.
- **Thông điệp đã nằm trong hàng chờ:** quy định bước kiểm tra lựa chọn mới trước khi gửi và cách xử lý giới hạn không thể thu hồi của thông điệp đã gửi.
- **Không còn kết quả phù hợp:** thông báo hết lựa chọn và cho người dùng chủ động nới bộ lọc; không lặng lẽ bỏ qua lệnh chặn.
- **Dịch vụ cá nhân hóa gặp lỗi:** chuyển sang phương án chung an toàn, vẫn giữ các ràng buộc loại trừ còn hiệu lực.

Khi việc không dùng một nguồn dữ liệu đã có hiệu lực, nếu hệ thống không thể bảo đảm yêu cầu đó thì nên ngừng phần cá nhân hóa phụ thuộc nguồn ấy và dùng phương án thay thế. Không coi lỗi kỹ thuật là lý do tự bật lại một quyền đã tắt.

### 6.3. Kiểm tra khả năng sử dụng của điều khiển

Đánh giá bằng nhiệm vụ thực tế: “Hãy làm cho sản phẩm ngừng dùng lịch sử học để chọn gợi ý, nhưng giữ tiến độ đã hoàn thành”. Quan sát người dùng có tìm được, hiểu hậu quả và xác nhận đúng trạng thái không.

Điều khiển cũng cần có nhãn rõ, thao tác được bằng phương thức hỗ trợ phù hợp, thể hiện trạng thái không chỉ bằng màu sắc và không phụ thuộc duy nhất vào cử chỉ khó khám phá. Việc hoàn tác không nên khó tìm hơn thao tác ban đầu.

## 7. Giới hạn dữ liệu và tránh tạo vòng lặp giữ chân có hại

### 7.1. Thu thập ít hơn nhưng giải quyết đúng việc

Với gợi ý bài học theo mục tiêu, mục tiêu tự chọn và tiến độ có thể đủ cho phiên bản đầu. Chưa có lý do sản phẩm rõ ràng thì không bổ sung vị trí chính xác, danh bạ hoặc dữ liệu ngoài sản phẩm chỉ để làm hồ sơ phong phú hơn.

Không tự suy ra thuộc tính nhạy cảm hoặc hoàn cảnh riêng tư từ hành vi rời rạc để tác động tới người dùng. Một người tìm nội dung về một vấn đề không nhất thiết có vấn đề đó. Dữ liệu tổng hợp cũng không tự bảo đảm không còn rủi ro nhận diện hoặc tiết lộ.

PM cần phối hợp người phụ trách quyền riêng tư, bảo mật và pháp lý để xác định yêu cầu theo thị trường và nhóm người dùng thực tế. Bài học này tập trung vào thiết kế sản phẩm, không thay thế việc xác định căn cứ xử lý dữ liệu hay nghĩa vụ pháp lý cụ thể.

### 7.2. Tránh khóa người dùng vào một hồ sơ cũ

Cá nhân hóa có thể tạo vòng lặp:

```text
Hệ thống chỉ cho thấy một nhóm lựa chọn
    → Người dùng chủ yếu tương tác với nhóm đó
    → Hệ thống coi tương tác là bằng chứng sở thích mạnh
    → Nhóm lựa chọn ngày càng hẹp
```

Để kiểm chứng và hạn chế vòng lặp, có thể cung cấp mục khám phá, cho tìm kiếm toàn bộ danh mục và đánh giá độ đa dạng của kết quả. Việc khám phá vẫn phải tôn trọng những chủ đề đã bị chặn; không dùng “đa dạng hóa” làm lý do vượt giới hạn của người dùng.

Trong sản phẩm học tập, cần đo xem gợi ý có giúp tiến bộ hay chỉ liên tục chọn bài dễ. Trong sản phẩm công việc, cần đo hoàn thành công việc hay chỉ số lần quay lại kiểm tra. Mục tiêu giữ chân cần phù hợp với nhịp sử dụng tự nhiên của sản phẩm.

### 7.3. Không gây khó để giữ chỉ số đẹp

Những thiết kế cần tránh gồm:

- Bật lại cá nhân hóa sau mỗi lần đăng nhập mà không có lựa chọn mới của người dùng.
- Làm nút từ chối khó thấy hoặc dùng lời lẽ gây tội lỗi.
- Gộp quyền dùng lịch sử, nhận quảng bá và nhận thông báo dịch vụ thành một lựa chọn mơ hồ.
- Liên tục hỏi lại ngay sau khi người dùng vừa tắt.
- Cố ý làm chế độ không cá nhân hóa khó sử dụng để thúc ép bật lại.

Phương án thay thế có thể ít phù hợp hơn vì thiếu dữ liệu, nhưng vẫn cần hoạt động đúng và được trình bày trung thực. Không nên hứa trải nghiệm giống hệt nhau nếu cơ chế cung cấp thực sự khác nhau.

## 8. Đo lường cả giá trị giữ chân lẫn hiệu lực của quyền kiểm soát

### 8.1. Hệ thống chỉ số nhiều lớp

| Lớp chỉ số | Ví dụ | Vai trò |
|---|---|---|
| Kết quả giữ chân | Tỷ lệ quay lại thực hiện hành động cốt lõi trong cửa sổ đã chọn | Kiểm tra giá trị lặp lại |
| Kết quả nhiệm vụ | Hoàn thành bài và phần tự kiểm tra, hoàn thành công việc | Tránh tối ưu tương tác rỗng |
| Dẫn dắt | Tỷ lệ bắt đầu từ gợi ý, thời gian tìm bước tiếp theo | Chẩn đoán cơ chế tác động |
| Chất lượng trải nghiệm | Báo không phù hợp, bỏ dở, độ trễ | Theo dõi chi phí người dùng phải chịu |
| Quyền kiểm soát | Lưu lựa chọn thành công, tác dụng đúng phạm vi, vi phạm lệnh chặn | Kiểm tra lời hứa sản phẩm |
| Niềm tin và hiểu biết | Người dùng hiểu nguồn gợi ý và tác dụng của nút tắt | Phát hiện hiểu sai mà nhật ký không cho thấy |

Tỷ lệ mở cài đặt hay tỷ lệ tắt không có một hướng “tốt” duy nhất. Tăng tỷ lệ tắt có thể do điều khiển dễ tìm hơn, gợi ý kém hơn hoặc nhu cầu thay đổi. Cần kết hợp ngữ cảnh, nghiên cứu và kết quả sử dụng tiếp theo.

Một chỉ số về quyền kiểm soát có thể được định nghĩa:

```text
Tỷ lệ áp dụng lựa chọn đúng hạn
= Số yêu cầu hợp lệ được xác nhận áp dụng đúng phạm vi trong thời hạn cam kết
  / Tổng số yêu cầu hợp lệ đã đủ thời gian để đánh giá
```

Tách tỷ lệ này khỏi tỷ lệ “bấm nút thành công” và khỏi tỷ lệ “máy chủ nhận yêu cầu”. Không loại các lỗi hệ thống khỏi mẫu số chỉ để số liệu đẹp hơn. Với vi phạm như gợi ý lại mục đã chặn sau khi xác nhận có hiệu lực, cần theo dõi sự cố riêng và xác định điều kiện dừng.

### 8.2. Thiết kế sự kiện tối thiểu cần thiết

Một kế hoạch đo lường minh họa:

| Sự kiện | Cần phân biệt | Mục đích |
|---|---|---|
| Phân nhóm thử nghiệm | Nhóm, thời điểm, tiêu chí đủ điều kiện | Giữ mẫu số và đối chứng đúng |
| Gợi ý được nhìn thấy | Mã lần gợi ý, bề mặt, phiên bản chính sách | Không coi chỉ tải dữ liệu là đã xem |
| Hành động cốt lõi hoàn thành | Loại hành động, thời điểm, mã liên kết phù hợp | Đo kết quả sử dụng |
| Yêu cầu đổi lựa chọn | Loại điều khiển, phạm vi, mã yêu cầu | Đo ý định và liên kết quá trình lưu |
| Lựa chọn đã có hiệu lực hoặc thất bại | Mã yêu cầu, trạng thái, thời điểm | Đo tác dụng thực tế |
| Vi phạm ràng buộc được phát hiện | Loại vi phạm, bề mặt, phiên bản | Điều tra sự cố và chặn ra mắt |

Chốt trước thế nào là “được nhìn thấy”, cách chống đếm lặp và múi giờ sử dụng. Giới hạn quyền truy cập, thời gian lưu và dữ liệu đi kèm; không đưa nội dung nhạy cảm hoặc toàn bộ văn bản phản hồi vào nhật ký nếu không cần thiết. Mã định danh vẫn phải được quản lý theo chính sách dữ liệu, không mặc nhiên xem là vô hại.

Kế hoạch đo lường không cho phép vượt lựa chọn dữ liệu của người dùng. Nếu một nhóm không thể được đo theo thiết kế hiện tại, nêu rõ phạm vi kết luận và tìm phương pháp được phép thay vì âm thầm bổ sung theo dõi.

### 8.3. Thử nghiệm để biết điều gì thực sự gây thay đổi

- Chọn đơn vị phân nhóm phù hợp, thường là tài khoản hoặc hồ sơ khi trải nghiệm đi qua nhiều phiên. Tránh một người thấy hai nhóm trên hai thiết bị.
- So sánh với phương án mặc định có chất lượng, không phải một phiên bản bị làm yếu đi.
- Xác định chỉ số chính, cửa sổ giữ chân, mức cải thiện có ý nghĩa, chỉ số bảo vệ, cỡ mẫu và thời gian trước khi chạy.
- Đợi cohort có đủ thời gian quan sát. Không đưa người mới tham gia hôm qua vào mẫu số của chỉ số cần nhiều tuần.
- Phân tích chính theo nhóm được phân ngẫu nhiên ban đầu. Chỉ nhìn những người đã bật hoặc đã dùng cá nhân hóa sẽ tạo chọn lọc sau phân nhóm.
- Xem phân bố theo nhóm người dùng mới/cũ, mức dữ liệu sẵn có và trạng thái cá nhân hóa để chẩn đoán; không tùy tiện chọn phân nhóm thắng sau khi đã xem kết quả.
- Đối với sản phẩm có tương tác mạnh giữa người dùng hoặc nguồn cung hữu hạn, kiểm tra khả năng các nhóm ảnh hưởng lẫn nhau trước khi diễn giải như các quan sát độc lập.

Giữ các điều khiển cơ bản có hiệu lực ở cả hai nhóm. Không thử nghiệm bằng cách bỏ quyền từ chối hoặc cố tình làm một nhóm không thể sửa sai. Nếu muốn tách tác động của cách trình bày điều khiển và của thuật toán, thiết kế một thử nghiệm riêng trong đó mọi phương án đều tôn trọng cùng giới hạn tối thiểu.

## 9. Sản phẩm mẫu: có tăng giữ chân nhưng chưa nên mở rộng

Toàn bộ tên, số liệu và ngưỡng ở phần này là **giả định phục vụ học tập**, không phải kết quả của một sản phẩm thực tế hay chuẩn chung của ngành.

### 9.1. Bối cảnh và thiết kế

Sản phẩm Học Chủ Động có thư viện kỹ năng nghề nghiệp. Vấn đề được giả định là người học đã hoàn thành buổi đầu nhưng mất nhiều công tìm bài kế tiếp.

Đội thử nghiệm trên người dùng đã hoàn thành buổi đầu, phân ngẫu nhiên theo tài khoản:

- **Nhóm A:** danh sách chung theo thứ tự biên tập và bộ lọc chủ động.
- **Nhóm B:** xếp hạng theo mục tiêu tự chọn; chỉ dùng thêm lịch sử khi trạng thái lựa chọn của người dùng cho phép. Người không dùng lịch sử vẫn nằm trong nhóm B và có phương án thay thế đã thiết kế.
- Hai nhóm có cùng thư viện, cùng điều khiển mục tiêu, quyền dùng dữ liệu và cách báo không phù hợp. Không thay đổi giá hay lịch nhắc trong thử nghiệm.

Chỉ số chính được định nghĩa là **giữ chân hành động cốt lõi trong cửa sổ D28–D34**: tài khoản quay lại hoàn thành ít nhất một bài học kèm phần tự kiểm tra trong ngày thứ 28 đến hết ngày thứ 34 tính từ ngày phân nhóm D0. Đây là chỉ số theo cửa sổ, không phải chỉ số quay lại đúng ngày D28.

Hai chỉ số bảo vệ được chốt trước:

1. Dừng nếu phát hiện vi phạm đã xác nhận đối với lệnh chặn có hiệu lực trong phạm vi đã cam kết.
2. Không mở rộng khi tỷ lệ tài khoản báo ít nhất một gợi ý không phù hợp trong D0–D34 tăng quá **0,3 điểm phần trăm** so với A; vượt ngưỡng thì giữ quy mô và điều tra. Đây là ngưỡng vận hành giả định, không phải phép kiểm định thống kê.

Tất cả tài khoản trong bảng sau đã qua hết D34, có dữ liệu quan sát theo cùng chính sách, không mất dấu và không bị loại khỏi phân tích vì tắt cá nhân hóa.

### 9.2. Kết quả giả định

| Chỉ tiêu | Nhóm A | Nhóm B |
|---|---:|---:|
| Tài khoản được phân nhóm, đã đủ cửa sổ | 4.000 | 4.000 |
| Tài khoản có hành động cốt lõi trong D28–D34 | 1.200 | 1.320 |
| Tài khoản báo ít nhất một gợi ý không phù hợp trong D0–D34 | 48 | 72 |
| Vi phạm lệnh chặn đã được xác nhận | 0 | 0 |

Tính chỉ số chính:

```text
Giữ chân A = 1.200 / 4.000 = 30%
Giữ chân B = 1.320 / 4.000 = 33%

Chênh lệch tuyệt đối = 33% − 30% = 3 điểm phần trăm
Mức tăng tương đối = (33% − 30%) / 30% = 10%
```

Không viết “tăng 3%” nếu muốn nói tăng từ 30% lên 33%, vì cách nói đó dễ nhầm với tăng tương đối.

Tính chỉ số báo không phù hợp:

```text
A = 48 / 4.000 = 1,2%
B = 72 / 4.000 = 1,8%
Chênh lệch = 0,6 điểm phần trăm
```

Kết quả giữ chân có chiều hướng tốt, nhưng chỉ số báo không phù hợp vượt ngưỡng vận hành 0,3 điểm phần trăm đã thống nhất. **Quyết định theo kế hoạch là chưa mở rộng**, dù chưa phát hiện vi phạm lệnh chặn.

### 9.3. Điều tra và ra quyết định tiếp theo

Đội cần tìm hiểu:

- Báo không phù hợp tập trung ở chủ đề, độ khó hay nhóm thiếu dữ liệu nào?
- Người dùng báo vì nội dung thật sự không hợp hay vì nút báo bị hiểu sai?
- Nhóm B nhìn thấy nhiều gợi ý hơn hay mỗi lần gợi ý có chất lượng thấp hơn? Chỉ số theo tài khoản đang đo số người gặp vấn đề, chưa trả lời chất lượng trên mỗi lượt hiển thị.
- Sở thích cũ có đang lấn át mục tiêu mới không?
- Tác động giữ chân có đi kèm tiến bộ học tập, hay chỉ thêm bài dễ hoàn thành?

Không thể từ bảng này kết luận rằng “quyền kiểm soát làm tăng giữ chân”, bởi hai nhóm có cùng điều khiển. Thử nghiệm đánh giá gói chính sách xếp hạng của B so với danh sách A trong bối cảnh đã nêu.

Bảng tổng hợp cũng chưa thay thế phân tích độ bất định, kế hoạch cỡ mẫu, kiểm tra tính toàn vẹn phân nhóm và chất lượng dữ liệu. Không nên khẳng định hiệu quả dài hạn chắc chắn chỉ từ các tỷ lệ điểm. Quyết định giữ quy mô ở đây dựa vào quy tắc bảo vệ vận hành đã chốt, không phải khẳng định chênh lệch báo lỗi đã được chứng minh bằng kiểm định.

Sau khi sửa nguyên nhân, đội cần xác nhận quyền kiểm soát vẫn hoạt động, theo dõi lại chỉ số bảo vệ và chạy đánh giá tiếp theo theo kế hoạch mới. Không đổi ngưỡng sau khi thấy kết quả chỉ để hợp thức hóa việc ra mắt.

### 9.4. Đầu ra hoàn chỉnh: bản quyết định và bộ tiêu chí chấp nhận

Để nối kết quả thử nghiệm với hành động sản phẩm, PM bàn giao bộ quyết định dưới đây cho thiết kế, kỹ thuật, dữ liệu và hỗ trợ. Chính sách chi tiết trong bảng là **thiết kế giả định của ca Học Chủ Động**, không phải tính năng đã được kiểm chứng ngoài thực tế.

| Thành phần | Quyết định bàn giao |
|---|---|
| Vấn đề, đối tượng | Người đã hoàn thành buổi đầu khó tìm bài kế tiếp; không dùng cá nhân hóa để che lỗi tải bài hoặc thiếu nội dung |
| Giá trị và phạm vi | Giúp chọn bước tiếp theo trong cùng hồ sơ học; gợi ý trang chủ và email học tập áp dụng cùng lựa chọn loại trừ; tìm kiếm chủ động vẫn tìm được bài đã ẩn và được giải thích riêng |
| Dữ liệu đầu vào | Mục tiêu do người dùng chọn, danh mục bài được phép truy cập, các lựa chọn chặn và trạng thái cho phép dùng lịch sử; lịch sử chỉ tham gia xếp hạng khi trạng thái đó cho phép |
| Quy tắc lựa chọn | Lọc quyền truy cập và mục đã chặn trước, sau đó ưu tiên mục tiêu tự chọn, cuối cùng dùng thứ tự biên tập; không có mục tiêu thì dùng thứ tự biên tập trên tập còn hợp lệ |
| Điều khiển và lời hứa | Có “Đổi mục tiêu”, “Ẩn khỏi gợi ý” và “Không dùng lịch sử để gợi ý”; thao tác cuối không xóa tiến độ hay lịch sử và không xóa các mục đã chặn |
| Xác nhận và đồng bộ | Chỉ báo “Đã áp dụng cho hồ sơ” khi lựa chọn được lưu có hiệu lực; mỗi lần lấy gợi ý trực tuyến phải dùng lựa chọn có hiệu lực mới nhất; thiết bị mất mạng được báo chưa thể xác nhận trạng thái toàn hồ sơ |
| Đo lường | Phân tích theo nhóm phân ngẫu nhiên ban đầu, dùng cửa sổ D28–D34 và mẫu số đã đủ cửa sổ; giữ người tắt dùng lịch sử trong nhóm được phân |
| Quyết định hiện tại | Chưa mở rộng B: giữ chân tăng 3 điểm phần trăm nhưng báo không phù hợp tăng 0,6 điểm phần trăm, vượt ngưỡng 0,3 đã chốt |
| Việc tiếp theo và chủ sở hữu | PM giữ quyết định quy mô; thiết kế và nghiên cứu tìm nguyên nhân báo không phù hợp; kỹ thuật kiểm thử điều khiển; dữ liệu kiểm tra phân nhóm và độ bất định trước đề xuất đánh giá tiếp theo |
| Điều kiện dừng và quay về | Vi phạm lệnh chặn đã xác nhận: dừng phần gợi ý bị ảnh hưởng và điều tra; nếu quay về danh sách biên tập vẫn lọc các mục bị chặn và không bật lại việc dùng lịch sử |

**Một lượt sử dụng đầu-cuối:** Hồ sơ Lan chọn mục tiêu “Thuyết trình”, đã tắt dùng lịch sử và đã chặn bài T01. Danh mục hợp quyền truy cập gồm T01 và T02 thuộc Thuyết trình, Q01 thuộc Quản lý; thứ tự biên tập là T01, T02, Q01. Gợi ý trả T02 rồi Q01, không trả T01; nhãn T02 là “Theo mục tiêu Thuyết trình bạn đã chọn”, không phải “Dựa trên lịch sử học”. Lan hoàn thành T02 cùng phần tự kiểm tra; sự kiện hợp lệ được tính vào chỉ số giữ chân nếu diễn ra trong D28–D34, còn việc dùng nó để xếp hạng vẫn bị tắt. Nếu email gợi ý T01 chưa gửi đang chờ, hệ thống loại T01 trước khi gửi hoặc hủy email khi không còn nội dung hợp lệ.

Các tiêu chí chấp nhận sau là một phần của sản phẩm bàn giao, không chỉ là ghi chú giao diện:

| Mã | Given (điều kiện) | When (hành động) | Then (kết quả cần nghiệm thu) |
|---|---|---|---|
| AC1 | Lan đã chặn T01 và lựa chọn đã có hiệu lực | Trang chủ hoặc bộ gửi email chuẩn bị gợi ý | T01 bị loại; tìm kiếm chủ động tuân theo giải thích phạm vi ở trên |
| AC2 | Lan tắt dùng lịch sử nhưng giữ mục tiêu Thuyết trình | Hệ thống lấy danh sách tiếp theo | Dùng mục tiêu và thứ tự biên tập, không dùng lịch sử; tiến độ và lệnh chặn không bị xóa |
| AC3 | Lưu lựa chọn chưa được máy chủ xác nhận vì mất mạng | Lan bấm tắt dùng lịch sử | Ngừng phần gợi ý phụ thuộc lịch sử trên thiết bị này, báo đang chờ áp dụng cho hồ sơ; không khẳng định thiết bị khác đã cập nhật |
| AC4 | Lựa chọn mới đã có hiệu lực trên hồ sơ | Thiết bị thứ hai trực tuyến lấy gợi ý | Dùng lựa chọn mới; không phát lại danh sách đệm trái lệnh chặn |
| AC5 | Tất cả bài hợp quyền truy cập còn lại đều bị chặn | Hệ thống tạo gợi ý | Hiện trạng thái rỗng và lối sửa lựa chọn; không tự gỡ chặn để lấp danh sách |

**Vì sao chọn thiết kế này:**

1. **Lọc trước, xếp hạng sau:** Tách ràng buộc cứng khỏi điểm phù hợp, giúp việc tăng chất lượng xếp hạng không thể tự hợp thức hóa một bài đã bị chặn.
2. **Tách lịch sử, mục tiêu và tiến độ:** Lan vẫn nhận giá trị từ mục tiêu chủ động khi không dùng lịch sử, nên người từ chối không bị buộc rời khỏi luồng học và vẫn ở trong phân tích thử nghiệm.
3. **Dùng điều kiện bảo vệ đặt trước để ra quyết định:** Kết quả giữ chân tốt không đủ bù việc vượt giới hạn trải nghiệm đã thống nhất; đội có đầu việc điều tra thay vì chỉ chọn tỷ lệ thuận mắt.

**Nhánh ngoại lệ:** Nếu dịch vụ không xác minh được trạng thái chặn mới nhất, không phục vụ lại gợi ý đệm có thể trái cam kết. Tạm ẩn gợi ý, thông báo chưa tải được và giữ tìm kiếm chủ động theo chính sách đã nêu; thử lại khi xác minh được trạng thái. Không mất mục nào trong thư viện chỉ vì gợi ý tạm ngừng, và không báo lựa chọn đã được đồng bộ khi chưa có xác nhận.

## 10. Biến quyết định thành đặc tả và lộ trình khả thi

### 10.1. Khung đặc tả ngắn cho PM

Một đề xuất cá nhân hóa sẵn sàng thảo luận nên có:

1. **Vấn đề và nhóm người dùng:** điểm đứt gãy trong hành trình, bằng chứng hiện có và điều chưa biết.
2. **Giá trị và định vị:** kết quả người dùng nhận được; vì sao tốt hơn phương án chung hiện tại.
3. **Phạm vi:** bề mặt nào thay đổi, trường hợp nào không làm; không tự mở rộng sang quảng bá hoặc mục đích khác.
4. **Tín hiệu và chính sách quyết định:** nguồn, độ mới, ưu tiên khi xung đột, ràng buộc cứng và sở thích mềm.
5. **Quyền kiểm soát:** vị trí, ý nghĩa, phạm vi, thời điểm áp dụng, hoàn tác và phương án khi từ chối.
6. **Trạng thái lỗi:** mất mạng, đồng bộ chậm, thiếu kết quả, lỗi dịch vụ, thay đổi đồng thời.
7. **Đo lường:** chỉ số chính, chỉ số bảo vệ, định nghĩa sự kiện và giới hạn dữ liệu.
8. **Ra mắt và vận hành:** chủ sở hữu, tiêu chí mở rộng/dừng, hỗ trợ và cách quay về phương án thay thế.

### 10.2. Tiêu chí chấp nhận kiểm tra được

Thay “người dùng có toàn quyền kiểm soát” bằng những điều kiện cụ thể, chẳng hạn:

| Tình huống | Kết quả cần kiểm tra |
|---|---|
| Người dùng không khai báo sở thích | Vẫn có danh sách chung và có thể đạt giá trị đầu tiên |
| Người dùng ẩn một bài và nhận xác nhận đã áp dụng | Bài không xuất hiện lại trong gợi ý thuộc phạm vi đã hứa; tìm kiếm tuân theo giải thích riêng |
| Người dùng sửa mục tiêu | Gợi ý phản ánh mục tiêu mới theo thời hạn đã công bố; tiến độ không bị xóa ngoài ý muốn |
| Người dùng tắt dùng lịch sử | Xếp hạng chuyển sang phương án không phụ thuộc lịch sử đó; không tự bật lại qua lần đăng nhập mới |
| Thao tác lưu thất bại | Có thông báo rõ, thử lại được, không hiện trạng thái hoàn tất sai |
| Không có kết quả hợp ràng buộc | Có trạng thái rỗng hữu ích và lựa chọn nới điều kiện do người dùng thực hiện |
| Thông điệp chưa gửi khi lựa chọn mới có hiệu lực | Được kiểm tra và xử lý theo phạm vi lựa chọn mới |
| Người dùng cần công nghệ hỗ trợ | Tìm, hiểu và thay đổi được cùng lựa chọn như các người dùng khác |

PM chịu trách nhiệm làm rõ lời hứa; thiết kế thể hiện lời hứa dễ hiểu; kỹ thuật và dữ liệu xác định cách thực thi, đo và phát hiện vi phạm. Các tiêu chí không nên chỉ được kiểm tra trong đường đi thuận lợi trên một màn hình.

### 10.3. Lộ trình theo mức học hỏi

- **Bước đầu:** sửa trải nghiệm mặc định, chuẩn hóa phân loại nội dung và cho người dùng chọn mục tiêu, dùng bộ lọc.
- **Bản thử nhỏ:** thêm quy tắc gợi ý đơn giản, lời giải thích đúng và điều khiển có tác dụng; xác nhận người dùng hiểu.
- **Thử nghiệm có đối chứng:** giữ ổn định các yếu tố khác, đo kết quả cốt lõi và chỉ số bảo vệ qua đủ chu kỳ.
- **Mở rộng có điều kiện:** tăng phạm vi khi dữ liệu đủ tin cậy, quyền kiểm soát đạt cam kết và lợi ích vượt chi phí vận hành.
- **Nâng cấp cơ chế lựa chọn:** chỉ tăng độ phức tạp khi đã chỉ ra giới hạn của quy tắc đơn giản và có khả năng duy trì chất lượng.

Thông điệp ra mắt nên nói lợi ích và giới hạn: sản phẩm giúp chọn bước tiếp theo dựa trên thông tin nào, người dùng đổi ở đâu và có lựa chọn thay thế nào. Tránh hứa “hiểu bạn hoàn toàn”. Đội hỗ trợ cần biết khác biệt giữa ẩn, tắt, đặt lại và xóa để không hướng dẫn sai.

Khi quay về phương án cũ, vẫn phải giữ các lựa chọn chặn và tắt đã có hiệu lực. Khôi phục thuật toán không đồng nghĩa được khôi phục trạng thái dữ liệu trái với quyết định mới nhất của người dùng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Thấy lượt nhấp gợi ý tăng liền tuyên bố giữ chân tăng | Nhầm chỉ số dẫn dắt với kết quả; gợi ý có thể chỉ gây tò mò mà không giúp hoàn thành việc | Chọn hành động cốt lõi và cửa sổ quay lại; đối chiếu hoàn thành nhiệm vụ cùng chỉ số bảo vệ. Sai: “CTR tăng nên mở rộng”; đúng: “Chờ cohort đủ cửa sổ và kiểm tra kết quả học” |
| Một lượt mở mới làm xuất hiện lại chủ đề đã chặn | Xếp tín hiệu suy ra cao hơn ý định trực tiếp; phá lời hứa và tạo vòng lặp gợi ý sai | Tách danh sách loại trừ khỏi điểm xếp hạng; kiểm thử lượt mở hoặc đổi thuật toán không tự gỡ lệnh chặn |
| Dùng “Ẩn”, “Ít hơn” và “Đặt lại” như cùng một thao tác | Không định nghĩa mức tác động; người dùng tưởng đã loại bỏ nhưng hệ thống chỉ giảm điểm | Viết hợp đồng cho từng nút: đối tượng, phạm vi, thời điểm, hoàn tác. Sai: “Làm mới”; đúng: “Đặt lại sở thích suy ra, giữ tiến độ và mục đã chặn” |
| Báo “Đã áp dụng toàn tài khoản” ngay khi người dùng bấm | Nhầm thao tác cục bộ với trạng thái đã lưu có hiệu lực; thiết bị khác vẫn dùng dữ liệu cũ | Tách đang chờ, thành công và thất bại; chỉ xác nhận phạm vi đã thực thi, có thử lại và kiểm tra đồng bộ trước khi báo hoàn tất |
| Chỉ kiểm tra gợi ý trên màn hình hiện tại, quên đệm và email đang chờ | Nhóm triển khai chia theo bề mặt thay vì theo lời hứa hồ sơ; mục bị chặn quay lại qua kênh khác | Lập bảng phạm vi; lọc theo lựa chọn có hiệu lực khi lấy gợi ý và trước khi gửi email; kiểm thử khôi phục phiên và quay về thuật toán cũ |
| Chỉ so sánh người đã bật cá nhân hóa với nhóm đối chứng | Tự chọn nhóm sau phân ngẫu nhiên; người bật có thể sẵn động lực quay lại cao hơn | Phân tích chính theo nhóm được phân ban đầu, giữ cả người tắt; dùng phân nhóm theo trạng thái để chẩn đoán, không thay kết luận nhân quả của thử nghiệm |

## Bài thực hành

Các bài dưới đây dùng dữ kiện giả định; trừ Bài 2 dẫn lại ca Học Chủ Động, mỗi bài là một tình huống độc lập.

### Bài 1. Viết giả thuyết trước khi chọn giải pháp

Một công cụ quản lý công việc thấy người dùng ít quay lại bảng điều khiển gợi ý. Đội đề xuất thu thập thêm hành vi để “hiểu người dùng hơn”, nhưng chưa biết người dùng có cần bảng điều khiển này không.

Hãy nêu một câu hỏi nghiên cứu, một phương án thử ít dữ liệu hơn và một chỉ số kết quả công việc để tránh chỉ tối ưu lượt mở bảng. Không mặc định rằng ít mở bảng đồng nghĩa ít nhận giá trị. Đầu ra gồm ba ý tương ứng và một giả thuyết theo mẫu ở mục 3.2; đánh dấu rõ giả thuyết còn cần kiểm chứng, không tự thêm số liệu kết quả.

### Bài 2. Đánh giá quyết định mở rộng

Dùng đúng dữ liệu của tình huống Học Chủ Động ở mục 9:

1. Tính mức tăng giữ chân tuyệt đối và tương đối của B so với A.
2. Tính chênh lệch tỷ lệ tài khoản báo không phù hợp. Có đạt ngưỡng vận hành đã đặt không?
3. Viết quyết định mở rộng hoặc giữ quy mô trong tối đa bốn câu.
4. Nêu hai điều chưa thể kết luận từ bảng tổng hợp.

### Bài 3. Sửa một điều khiển mơ hồ

Một sản phẩm có nút “Làm mới trải nghiệm”. Khi bấm, người dùng không biết thao tác có xóa tiến độ, xóa lịch sử hay chỉ đổi danh sách gợi ý. Hệ thống hiện chỉ có khả năng đặt lại sở thích suy ra cho hồ sơ hiện tại; tiến độ và lịch sử hoạt động vẫn được giữ. Các mục đã chặn cũng vẫn được giữ để tránh gợi ý lại ngoài ý muốn.

Hãy viết:

1. Tên thao tác và phần giải thích phù hợp khả năng thật.
2. Xác nhận trước khi thực hiện, nếu cần do khó hoàn tác.
3. Thông báo khi áp dụng thành công và khi chưa đồng bộ được.
4. Ba tiêu chí chấp nhận, trong đó có một trường hợp nhiều thiết bị.

### Bài 4. Thiết kế chính sách theo hồ sơ và kiểm tra phương án quay về

Sản phẩm Góc Đọc có hai hồ sơ P và Q trên cùng tài khoản. Cả hai chọn mục tiêu “Giao tiếp”; riêng P đã tắt dùng lịch sử và chặn bài K01, Q vẫn cho dùng lịch sử và không chặn bài nào. Bài K01, K02 thuộc Giao tiếp; K03 thuộc Viết. Cả ba có quyền truy cập, thứ tự biên tập là K01, K02, K03. Bản thử **chưa dùng lịch sử ở bất kỳ hồ sơ nào**: chỉ lọc quyền truy cập và mục đã chặn, ưu tiên mục tiêu đã chọn rồi theo thứ tự biên tập; các bài khác mục tiêu vẫn có thể nằm sau. Trang chủ và email gợi ý cùng chịu lựa chọn loại trừ của từng hồ sơ; email K01 cho P đang chờ, chưa gửi. Các lựa chọn đã có hiệu lực trên máy chủ.

Đầu ra cần có:

1. Bảng quyết định cho gợi ý của P, của Q và email đang chờ của P; ghi rõ dữ liệu nào không được dùng và không trộn lựa chọn giữa hai hồ sơ.
2. Nhánh biên riêng: P chặn thêm K02 và đồng thời mất quyền truy cập K03. Viết kết quả và lời giải thích, không tự nới điều kiện.
3. Bốn tiêu chí Given–When–Then bao phủ tách hồ sơ, tắt dùng lịch sử, email đang chờ và lỗi lấy trạng thái mới nhất trên thiết bị thứ hai.
4. Một phép kiểm tra khi quay về danh sách biên tập: các lệnh chặn và trạng thái dùng lịch sử nào phải được giữ? Không thay đổi kết quả Bài 2 bằng dữ liệu của ca này.

## Câu hỏi tự kiểm tra

1. Tùy chỉnh chủ động khác cá nhân hóa theo từng người ở điểm nào? Hai cơ chế có thể cùng tồn tại không?
2. Vì sao “không dùng lịch sử để gợi ý” không đồng nghĩa “xóa lịch sử” hoặc “tắt mọi hình thức cá nhân hóa”?
3. Nếu một người vừa mở bài thuộc chủ đề đã chặn gợi ý, lượt mở đó có tự cho phép gỡ chặn không? Vì sao?
4. Tỷ lệ tài khoản báo không phù hợp tăng cho biết điều gì, và vì sao chưa thể suy ra chất lượng trên mỗi lượt hiển thị giảm?
5. Vì sao việc chỉ giữ người đã sử dụng gợi ý trong phân tích chính có thể làm sai kết luận nhân quả, dù thử nghiệm ban đầu được phân ngẫu nhiên?
6. Nếu dịch vụ cá nhân hóa lỗi và sản phẩm quay về danh sách chung, điều gì phải được giữ từ các lựa chọn trước đó? Vì sao danh sách chung vẫn có thể không an toàn về cam kết?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

- Câu hỏi nghiên cứu: “Lần gần nhất bạn hoàn thành công việc mà không mở bảng gợi ý, bạn đã làm theo cách nào?” Câu hỏi kiểm tra giá trị ngoài bảng thay vì mặc định ít mở là có vấn đề.
- Thử ít dữ liệu hơn: cho chọn loại công việc đang làm và thử một danh sách bước tiếp theo theo quy tắc, có thể bỏ qua hoặc tắt. Cách này kiểm tra nhu cầu mà chưa cần thu thêm hành vi.
- Chỉ số kết quả: tỷ lệ hoàn thành công việc dự định trong chu kỳ phù hợp hoặc thời gian đạt kết quả, kèm kiểm tra chất lượng. Lượt mở bảng là chỉ số chẩn đoán, không phải mục tiêu cuối cùng.
- Giả thuyết cần kiểm chứng: “Với người đang tìm bước tiếp theo nhưng chưa hoàn thành việc, danh sách theo loại công việc tự chọn có thể giảm công sức lập kế hoạch. Đo tỷ lệ hoàn thành việc dự định trong chu kỳ làm việc đã thống nhất; theo dõi bỏ dở và báo không phù hợp; cho dùng danh sách chung khi không chọn loại việc.” Cần xác minh nhóm có trở ngại đó và chốt chu kỳ cùng ngưỡng trước thử nghiệm, chưa kết luận công cụ hiện tại đang thất bại.

### Bài 2

- Giữ chân A = 1.200 / 4.000 = 30%; B = 1.320 / 4.000 = 33%. Tăng **3 điểm phần trăm**, tương đương **10% tương đối**, vì mức tăng tương đối lấy mức A làm gốc.
- Báo không phù hợp tăng từ **1,2% lên 1,8%**, tức **0,6 điểm phần trăm**, vượt ngưỡng 0,3 điểm phần trăm.
- Quyết định: “Chưa mở rộng B. Giữ quy mô và điều tra chất lượng gợi ý, kiểm tra dữ liệu và các nhóm bị ảnh hưởng. Không đổi ngưỡng sau khi xem số liệu. Chỉ đề xuất đánh giá tiếp theo khi đã xử lý nguyên nhân và kiểm tra quyền kiểm soát.” Chỉ số bảo vệ là điều kiện ra quyết định đã đặt trước, không bị thay thế bởi chiều hướng tốt của giữ chân.
- Chưa kết luận quyền kiểm soát là nguyên nhân tăng giữ chân, vì điều khiển giống nhau ở cả hai nhóm. Chưa kết luận hiệu quả dài hạn chắc chắn hoặc chất lượng trên mỗi lượt gợi ý, vì bảng chưa có các bằng chứng đó.

### Bài 3

Một phương án phù hợp:

> **Đặt lại sở thích suy ra**  
> Bắt đầu lại hồ sơ sở thích dùng để gợi ý cho hồ sơ hiện tại. Tiến độ, lịch sử hoạt động và các mục bạn đã chặn vẫn được giữ. Thao tác này không xóa lịch sử.

Nếu không thể hoàn tác, xác nhận trước khi thực hiện: “Đặt lại sở thích suy ra của hồ sơ này? Bạn không thể hoàn tác; tiến độ, lịch sử và mục đã chặn vẫn được giữ.” Nếu có khả năng hoàn tác thật, mô tả đúng khả năng đó thay vì thêm nút không hoạt động.

Thông báo thành công có thể là “Đã đặt lại sở thích suy ra của hồ sơ này. Tiến độ và mục đã chặn không đổi”, chỉ sau khi lựa chọn đã có hiệu lực. Khi chưa đồng bộ, ghi “Đang chờ cập nhật hồ sơ trên tài khoản. Chưa xác nhận thay đổi trên thiết bị khác”, nếu đó là trạng thái thật; có lối thử lại khi thất bại. Không hứa mọi thiết bị đã đổi chỉ vì màn hình hiện tại đã đổi.

Ba tiêu chí chấp nhận:

1. **Given** hồ sơ có tiến độ và lịch sử, **When** đặt lại thành công, **Then** hai loại dữ liệu này không đổi. Điều này phân biệt đặt lại suy luận với xóa bản ghi.
2. **Given** hồ sơ đã chặn bài X, **When** đặt lại rồi lấy gợi ý, **Then** X vẫn bị loại trong phạm vi cam kết. Đặt lại không phải thao tác ngầm gỡ chặn.
3. **Given** máy chủ đã xác nhận đặt lại cho hồ sơ, **When** thiết bị thứ hai trực tuyến lấy gợi ý mới, **Then** dùng trạng thái đã đặt lại, giữ lệnh chặn; nếu chưa xác minh được thì không tuyên bố đồng bộ xong. Trường hợp này kiểm tra lời hứa ngoài một màn hình.

### Bài 4

| Trường hợp | Đầu ra dự kiến và giải thích |
|---|---|
| Trang chủ P | K02, K03; K01 bị chặn. Không dùng lịch sử của P, vì P đã tắt; chỉ dùng mục tiêu, quyền truy cập, chặn và thứ tự biên tập |
| Trang chủ Q | K01, K02, K03 theo chính sách của bản thử; không kế thừa lệnh chặn của P. Q cho dùng lịch sử nhưng bản thử không cần dùng, nên sự cho phép không buộc sản phẩm phải thu hoặc sử dụng thêm |
| Email K01 cho P chưa gửi | Loại K01 trước khi gửi; có thể thay bằng K02 theo chính sách đã xác định hoặc hủy email. Không gửi K01 chỉ vì đã tạo email trước đó |
| Biên: P chặn thêm K02, mất quyền K03 | Không còn gợi ý. Thông báo “Chưa có bài phù hợp với quyền truy cập và lựa chọn hiện tại”; cho xem/sửa lựa chọn chủ động, không tự bỏ chặn hoặc mở quyền |

Bốn tiêu chí chấp nhận mẫu:

1. **Given** P đã chặn K01 và Q chưa chặn, **When** lấy gợi ý cho từng hồ sơ, **Then** K01 bị loại ở P nhưng có thể xuất hiện ở Q. Khóa phạm vi theo hồ sơ tránh trộn ý định.
2. **Given** P tắt dùng lịch sử, **When** tạo danh sách hoặc đăng nhập lại, **Then** không đọc lịch sử cho mục đích xếp hạng, không tự bật lại; tiến độ vẫn còn. Tắt một mục đích không phải xóa dữ liệu khác.
3. **Given** email K01 cho P chưa gửi và lệnh chặn có hiệu lực, **When** bộ gửi chuẩn bị gửi, **Then** kiểm tra lại và không gửi K01. Quyền kiểm soát không dừng ở trang chủ.
4. **Given** thiết bị thứ hai không lấy được trạng thái lựa chọn mới nhất, **When** cần dựng gợi ý, **Then** tạm không hiện gợi ý chưa xác minh, báo chưa tải được và cho thử lại; không báo đồng bộ hoàn tất. Lỗi không được làm mất lệnh chặn.

Kiểm tra quay về: chuyển cơ chế xếp hạng sang thứ tự biên tập rồi thử lại P và Q. Vẫn loại K01 ở P, giữ lịch sử của P ở trạng thái không dùng và không đổi trạng thái cho phép của Q. Nếu đang ở nhánh biên, P vẫn không có kết quả; quay về cơ chế cũ không khôi phục quyền truy cập K03 hay gỡ chặn K02. Phép kiểm tra này giữ lời hứa người dùng độc lập với phiên bản thuật toán.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. **Tùy chỉnh là lựa chọn trực tiếp; cá nhân hóa là việc hệ thống chọn hoặc xếp hạng cho từng người.** Chúng có thể kết hợp: người dùng chọn mục tiêu, hệ thống xếp hạng bài theo mục tiêu đó. Nguồn quyết định khác nhau nên cần ghi rõ phần nào có thể sửa trực tiếp.
2. **Đó là giới hạn một nguồn dữ liệu cho một mục đích.** Lịch sử có thể vẫn được giữ theo chính sách để xem lại tiến độ; mục tiêu tự chọn vẫn có thể giúp xếp hạng. Phải có thao tác riêng nếu muốn xóa bản ghi hoặc tắt thêm cơ chế khác, tránh hứa quá khả năng thật.
3. **Không.** Lượt mở là tín hiệu có thể đa nghĩa và có thể đến từ tìm kiếm chủ động; nó không phải yêu cầu thay đổi điều khiển. Chỉ thay lệnh chặn qua lựa chọn rõ ràng theo chính sách đã công bố.
4. **Có nhiều tài khoản báo vấn đề hơn trong cửa sổ đo, theo mẫu số đã định nghĩa.** Nếu B có nhiều lượt hiển thị hơn, số người gặp ít nhất một vấn đề có thể tăng dù tỷ lệ vấn đề trên mỗi lượt không tăng. Cần dữ liệu lượt hiển thị và số báo tương ứng mới đánh giá được góc nhìn đó; vẫn giữ nguyên quy tắc bảo vệ theo tài khoản đã chốt.
5. **Việc sử dụng gợi ý là kết quả có thể chịu tác động của thử nghiệm.** Lọc theo nó sau phân nhóm có thể giữ lại nhóm vốn có động lực cao hoặc chịu ảnh hưởng khác nhau ở hai nhánh, làm mất tính so sánh ban đầu. Phân tích chính theo nhóm phân ban đầu tránh kiểu chọn mẫu này; không giải quyết lỗi dữ liệu bằng cách lặng lẽ loại người tắt.
6. **Giữ các lệnh chặn, trạng thái tắt và phạm vi dữ liệu được phép dùng còn hiệu lực.** Danh sách chung hoặc bộ đệm cũ vẫn có thể chứa mục bị chặn, nên cần lọc trước khi phục vụ; nếu không xác minh được ràng buộc thì dùng trạng thái tạm ngừng phù hợp thay vì bỏ qua. Đổi thuật toán không phải được phép đổi lựa chọn người dùng.

</details>

## Checklist nghiệm thu

- [ ] Xác định nhóm người dùng, điểm đứt gãy và hành động có giá trị; giả thuyết không chỉ dựa vào lượt nhấp.
- [ ] Ghi nguồn, mục đích, độ mới, phạm vi và vòng đời cho từng tín hiệu; loại dữ liệu chưa chứng minh cần thiết.
- [ ] Phân biệt điều khiển ẩn, ít hơn, chặn, tắt dùng lịch sử, đặt lại và xóa bằng tác động kiểm chứng được.
- [ ] Có danh sách thay thế dùng được cho người mới hoặc người từ chối dùng lịch sử; không làm yếu có chủ ý để ép bật.
- [ ] Kiểm thử ràng buộc cứng trước xếp hạng, gồm trường hợp không còn bài hợp lệ và đổi mục tiêu.
- [ ] Thông báo phân biệt đang chờ, đã áp dụng và thất bại; thử mất mạng, bộ đệm cũ, thiết bị thứ hai và thay đổi xung đột.
- [ ] Lập bảng phạm vi cho trang chủ, tìm kiếm và thông điệp; kiểm tra lựa chọn có hiệu lực trước khi gửi nội dung đang chờ.
- [ ] Định nghĩa cohort, đơn vị phân nhóm, hành động cốt lõi, cửa sổ và mẫu số; phân tích chính giữ nhóm phân ban đầu và đủ thời gian quan sát.
- [ ] Chốt chỉ số bảo vệ, ngưỡng dừng hoặc không mở rộng và người chịu trách nhiệm trước thử nghiệm; ghi nhận vi phạm lệnh chặn riêng.
- [ ] Quan sát người dùng tìm, hiểu và đổi được điều khiển; kiểm tra nhãn, trạng thái và thao tác bằng công nghệ hỗ trợ phù hợp.
- [ ] Thử quay về phương án biên tập mà vẫn giữ lệnh chặn và trạng thái tắt; ghi quyết định quy mô, bằng chứng thiếu và bước tiếp theo.

## Kết luận

Cá nhân hóa có giá trị khi làm giảm công sức và giúp người dùng tiến gần mục tiêu của chính họ. Quyền kiểm soát cần có ý nghĩa rõ, tác dụng thực và cách kiểm tra được trên toàn hành trình. PM cần quản lý cả hai như một gói quyết định sản phẩm: xác định vấn đề, chọn dữ liệu tối thiểu, kiểm chứng bằng kết quả giữ chân, giữ các giới hạn đã hứa và chỉ mở rộng khi lợi ích cùng chất lượng trải nghiệm đáp ứng tiêu chí đặt trước.

## Tài liệu tham khảo

1. [Google PAIR — People + AI Guidebook: Feedback + Control](https://pair.withgoogle.com/guidebook-v2/chapter/feedback-controls/)  
   Tra cứu khác biệt phản hồi trực tiếp/ngầm định, phạm vi và thời điểm phản hồi có tác dụng, cân bằng điều khiển với tự động hóa.
2. [Google PAIR — People + AI Guidebook: Explainability + Trust](https://pair.withgoogle.com/guidebook-v2/chapter/explainability-trust/)  
   Tra cứu cách giải thích nguồn dữ liệu, phạm vi cá nhân hóa và khả năng loại bỏ hoặc đặt lại dữ liệu để người dùng đánh giá đúng hệ thống.
3. [Microsoft HAX Toolkit — HAX Design Library](https://www.microsoft.com/en-us/haxtoolkit/library/)  
   Tra cứu hướng dẫn hỗ trợ sửa sai, phản hồi chi tiết, mô tả hệ quả hành động và điều khiển toàn cục, đặc biệt G9, G15, G16 và G17.
