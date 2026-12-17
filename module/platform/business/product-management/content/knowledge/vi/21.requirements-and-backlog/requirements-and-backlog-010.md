# Refinement backlog cùng kỹ thuật, thiết kế và kiểm thử

> **Trọng tâm bài học:** Cùng kỹ thuật, thiết kế và kiểm thử chuyển một yêu cầu mơ hồ thành lát cắt có giá trị, quy tắc rõ và ví dụ kiểm chứng được. **Nguyên tắc cốt lõi:** Ghi riêng quyết định, giả định và câu hỏi mở; không coi sự đồng thuận, nhãn đủ rõ hay một ước lượng là cam kết giao hàng.

## Mục tiêu học tập

- Chuẩn bị và điều phối một buổi refinement có sự tham gia của kỹ thuật, thiết kế và kiểm thử.
- Phát hiện khoảng trống giữa mục tiêu sản phẩm, luồng trải nghiệm, quy tắc nghiệp vụ và khả năng thực hiện.
- Chuyển một yêu cầu rộng thành lát cắt nhỏ với tiêu chí chấp nhận và cách kiểm chứng cụ thể.
- Phân biệt quyết định đã chốt, giả định cần kiểm chứng và phụ thuộc chưa được giải quyết.
- Quyết định nên đưa một mục vào thảo luận kế hoạch, tiếp tục khám phá, tách nhỏ hay loại khỏi backlog.

Một mục backlog có tiêu đề rõ chưa chắc đã đủ rõ để làm. “Cho khách đổi ngày giao hàng” nghe có vẻ nhỏ, nhưng có thể kéo theo câu hỏi về sức chứa của đội giao hàng, thời điểm khóa đơn, thông báo thành công, lỗi mạng và cách xử lý hai yêu cầu đồng thời. Nếu từng bộ phận tự trả lời theo một cách, nhóm có thể giao đúng những gì đã viết mà vẫn tạo ra trải nghiệm sai.

**Refinement backlog** là hoạt động cộng tác để làm rõ, chia nhỏ và cập nhật các mục backlog theo hiểu biết mới. Trong quản lý sản phẩm, hoạt động này nối vấn đề của người dùng với một phần việc có giá trị, khả thi và kiểm chứng được. Kết quả quan trọng nhất là hiểu biết chung và các quyết định đã được ghi lại, không phải số lượng trường được điền trong công cụ quản lý công việc.

Các tình huống, số liệu và tên trường trong bài là **ví dụ giả định để học**, không phải dữ liệu của một doanh nghiệp thực tế.

## 1. Refinement giải quyết điều gì?

### 1.1. Giảm những loại bất định khác nhau

Một yêu cầu sản phẩm có thể chứa ít nhất bốn loại bất định:

| Loại bất định | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Giá trị | Người dùng có thật sự gặp vấn đề và kết quả nào đáng theo đuổi? | Khách muốn tự dời ngày hay chủ yếu muốn biết ngày giao chính xác? |
| Trải nghiệm | Người dùng có hiểu và hoàn thành được việc đó không? | Khách có phân biệt ngày đang giữ với ngày vừa chọn không? |
| Khả thi | Hệ thống và quy trình vận hành có thực hiện được không? | Có nguồn dữ liệu đáng tin về sức chứa theo ngày không? |
| Kiểm chứng | Nhóm có nhận biết được hành vi đúng và tác động sau khi giao không? | Khi giao diện báo thành công, lịch giao ở phía vận hành đã thay đổi chưa? |

Không phải bất định nào cũng được giải bằng cách viết thêm yêu cầu. Một câu hỏi về giá trị có thể cần xem lại bằng chứng người dùng. Một câu hỏi về trải nghiệm có thể cần thử mẫu thiết kế. Một câu hỏi về tính khả thi có thể cần một đợt khảo sát kỹ thuật có giới hạn thời gian. Refinement giúp nhận ra việc cần làm tiếp theo, thay vì biến mọi câu hỏi thành một tính năng phải xây.

### 1.2. Không nhầm refinement với các hoạt động lân cận

- **Khám phá sản phẩm:** tìm hiểu vấn đề và kiểm chứng các giả thuyết có giá trị. Refinement có thể phát hiện nhu cầu quay lại khám phá, nhưng không thay thế bằng chứng bằng sự đồng thuận trong phòng họp.
- **Ưu tiên backlog:** quyết định việc nào đáng làm trước dựa trên giá trị, rủi ro, chi phí và mục tiêu. Refinement cung cấp thông tin mới để cập nhật thứ tự đó.
- **Lập kế hoạch thực hiện:** lựa chọn phần việc phù hợp với năng lực, mục tiêu và điều kiện thực tế. Một mục đã refinement chưa đồng nghĩa với một cam kết giao hàng.
- **Thiết kế kỹ thuật chi tiết:** lựa chọn cách hiện thực hóa. Refinement cần đủ hiểu biết để đánh giá phương án và rủi ro; không cần quyết định trước mọi lớp mã hay mọi câu truy vấn.
- **Kiểm thử sản phẩm đã làm:** thực thi kiểm tra và đánh giá kết quả. Trong refinement, góc nhìn kiểm thử xuất hiện sớm để làm yêu cầu rõ hơn, không chỉ để nhận việc ở cuối.

Refinement có thể diễn ra bất đồng bộ qua nhận xét, trong một nhóm nhỏ hoặc trong một cuộc họp. Không có yêu cầu phải tổ chức cùng một nghi thức cho mọi mục backlog.

## 2. Cần có những gì trong một mục backlog để thảo luận hiệu quả?

Mức chi tiết nên tương xứng với độ gần thực hiện và mức rủi ro. Một ý tưởng cho quý sau không cần đặc tả từng trạng thái nút bấm. Một thay đổi sắp triển khai liên quan đến quyền truy cập hay dữ liệu quan trọng lại cần nhiều kiểm chứng hơn một chỉnh sửa câu chữ.

Một bản mô tả đầu vào hữu ích thường có:

1. **Vấn đề và nhóm người dùng:** ai đang gặp khó khăn, trong hoàn cảnh nào?
2. **Bằng chứng hiện có:** quan sát, phản hồi, số liệu hoặc kết quả thử nghiệm nào hỗ trợ việc giải quyết vấn đề?
3. **Kết quả mong muốn:** điều gì ở hành vi hoặc kết quả của người dùng cần thay đổi?
4. **Phạm vi sơ bộ:** trường hợp nào đang xét, trường hợp nào chưa xét?
5. **Luồng hoặc ví dụ:** một hành trình điển hình và ít nhất một tình huống không thuận lợi.
6. **Điều chưa biết:** giả định, câu hỏi, phụ thuộc hoặc ràng buộc cần cả nhóm xem xét.

Không cần chờ điền đủ mọi chi tiết mới mời đồng đội tham gia. Nếu PM đã chốt hết giải pháp, kỹ thuật chỉ được ước lượng và kiểm thử chỉ được nhận tiêu chí có sẵn, nhóm đã mất phần lớn giá trị của refinement.

### Mẫu mô tả ngắn

```text
Vấn đề:
Nhóm người dùng và hoàn cảnh:
Bằng chứng hiện có, nguồn và giới hạn của bằng chứng:
Kết quả mong muốn, cách đo:
Phạm vi dự kiến:
Ngoài phạm vi dự kiến:
Ví dụ luồng chính:
Câu hỏi cần cùng giải quyết:
Phụ thuộc đã biết:
```

Các trường này giúp bắt đầu cuộc trao đổi. Sau buổi làm việc, nhóm cần cập nhật phần mô tả chính, tránh để yêu cầu chính thức nằm rải rác trong hàng chục bình luận.

## 3. Ai tham gia và mỗi người đóng góp điều gì?

Một nhóm nhỏ thường có thể kết hợp bốn góc nhìn dưới đây. Tùy cách tổ chức, một người có thể đảm nhiệm nhiều góc nhìn; điều quan trọng là không bỏ sót chúng.

| Góc nhìn | Đóng góp chính | Câu hỏi có ích |
|---|---|---|
| Quản lý sản phẩm | Vấn đề, giá trị, ưu tiên, ranh giới phạm vi, cách đo | Nếu bỏ phần này, người dùng còn giải quyết được vấn đề không? |
| Kỹ thuật | Khả thi, dữ liệu, tích hợp, vận hành hệ thống, chi phí và phụ thuộc | Điều gì phải đúng trong hệ thống để lời hứa này được giữ? |
| Thiết kế | Hành trình, nội dung, khả năng hiểu, trạng thái và khả năng tiếp cận | Người dùng biết mình đang ở đâu và phải làm gì tiếp bằng cách nào? |
| Kiểm thử/chất lượng | Ví dụ, trường hợp biên, điều kiện lỗi, khả năng quan sát và hồi quy | Có tình huống nào khiến tiêu chí này đúng trên giấy nhưng sai khi dùng? |

Khi cần, mời thêm vận hành, hỗ trợ khách hàng, phân tích dữ liệu hoặc người phụ trách một hệ thống liên quan. Chỉ mời người cần thiết cho quyết định đang bàn, thay vì mặc định đưa toàn bộ tổ chức vào mọi cuộc họp.

### Trách nhiệm không biến mất trong sự cộng tác

- Người phụ trách sản phẩm chịu trách nhiệm làm rõ giá trị và thứ tự ưu tiên theo cơ chế của nhóm; không dùng quyền ưu tiên để tự quyết một phương án kỹ thuật mà chưa hiểu rủi ro.
- Người thực hiện đóng góp đánh giá về cách làm, độ lớn và tính khả thi; không thay vấn đề của người dùng bằng một danh sách việc kỹ thuật tiện triển khai.
- Thiết kế và kiểm thử cùng tham gia hình thành yêu cầu, không chỉ “duyệt” sản phẩm sau khi xây.
- Người điều phối bảo đảm câu hỏi được ghi nhận và quyết định có người chịu trách nhiệm. Người điều phối không nhất thiết phải là PM.

Một bất đồng có cơ sở là đầu ra hữu ích. Ví dụ, thiết kế đề xuất “báo thành công ngay để tạo cảm giác nhanh”, trong khi kỹ thuật chỉ xác nhận được lịch giao sau phản hồi từ hệ thống vận hành. Refinement cần giải quyết ý nghĩa của trạng thái thành công, không chỉ thống nhất màu của thông báo.

## 4. Quy trình trước, trong và sau buổi refinement

### 4.1. Trước buổi làm việc: chuẩn bị quyết định, không chỉ chuẩn bị tài liệu

**Chọn đúng mục.** Ưu tiên các mục sắp cần quyết định, có rủi ro đáng kể hoặc phụ thuộc có thời gian chờ. Không kéo toàn bộ backlog dài hạn vào cùng một buổi.

**Nêu câu hỏi muốn giải quyết.** Ví dụ: “Nhóm cần biết có thể giao một luồng dời ngày cho một vùng mà không đổi phí hay chưa.” Câu hỏi này giúp cuộc họp có ranh giới rõ hơn “cùng đọc lại ticket”.

**Gửi ngữ cảnh vừa đủ.** Chia sẻ vấn đề, bằng chứng, bản phác thảo và các câu hỏi mở trước buổi thảo luận. Đánh dấu rõ đâu là quyết định, đâu là gợi ý. Kỹ thuật và kiểm thử có thể nêu câu hỏi trước để thiết kế chuẩn bị các trạng thái còn thiếu.

**Kiểm tra người và dữ liệu cần thiết.** Nếu quyết định phụ thuộc vào quy tắc khóa lịch của vận hành mà không ai biết quy tắc đó, ghi rõ khoảng trống. Không thay bằng một giả định ngầm chỉ để giữ lịch họp.

### 4.2. Trong buổi làm việc: đi từ kết quả đến tình huống cụ thể

Một khung 45 phút minh họa cho một mục có độ phức tạp vừa phải:

| Thời lượng gợi ý | Nội dung | Đầu ra |
|---|---|---|
| 5 phút | Nhắc lại vấn đề, bằng chứng, kết quả mong muốn | Mọi người hiểu lý do cân nhắc làm |
| 10 phút | Đi qua luồng chính và ranh giới phạm vi | Cùng hình dung người dùng thực hiện việc gì |
| 15 phút | Thử ví dụ, ngoại lệ, lỗi và phụ thuộc | Tiêu chí rõ hơn, câu hỏi mới được lộ ra |
| 10 phút | Chia lát cắt, xem xét độ lớn và bất định | Phần việc khả thi hoặc nhu cầu khảo sát thêm |
| 5 phút | Chốt quyết định, người phụ trách, việc tiếp theo | Mục backlog được cập nhật có thể theo dõi |

Đây là công cụ điều phối, không phải thời lượng chuẩn cho mọi nhóm. Một mục đơn giản có thể xử lý trong vài nhận xét; một mục nhiều rủi ro cần nhiều phiên với dữ liệu bổ sung.

Có thể dùng một bảng gồm bốn vùng:

```text
QUY TẮC ĐÃ THỐNG NHẤT | VÍ DỤ MINH HỌA
CÂU HỎI CHƯA CÓ ĐÁP ÁN | VIỆC CẦN LÀM TIẾP, NGƯỜI PHỤ TRÁCH
```

Không ghi câu hỏi mở lẫn vào tiêu chí chấp nhận như thể đã được quyết định. Với chủ đề vượt phạm vi, đưa vào danh sách bàn sau kèm người xử lý. Danh sách đó không phải nơi cất vấn đề rồi quên.

### 4.3. Sau buổi làm việc: khép vòng hiểu biết

Người phụ trách cập nhật mục backlog với quyết định mới nhất, đường dẫn thiết kế liên quan, các ví dụ và phụ thuộc. Các bên tham gia kiểm tra lại phần ảnh hưởng đến mình.

Đầu ra của một mục có thể là:

- **Đủ rõ để cân nhắc thực hiện:** còn các chi tiết có thể quyết định trong quá trình làm, nhưng không còn khoảng trống trọng yếu chưa được nhận diện.
- **Cần khám phá thêm:** chưa đủ bằng chứng về vấn đề hoặc giá trị.
- **Cần khảo sát kỹ thuật/thiết kế:** có câu hỏi giới hạn, cần tìm câu trả lời trước khi chọn phương án.
- **Cần chia nhỏ:** mục đang gộp nhiều kết quả hoặc có độ lớn khó kiểm soát.
- **Bị chặn:** một phụ thuộc cần thiết chưa đáp ứng, có người theo dõi và điều kiện mở chặn.
- **Không tiếp tục:** thông tin mới cho thấy lợi ích không xứng đáng hoặc mục tiêu đã thay đổi.

Bỏ một mục không còn đáng làm khỏi backlog là một kết quả tốt. Refinement không có nhiệm vụ biến mọi ý tưởng thành việc phải giao.

### 4.4. Sơ đồ vòng quyết định refinement

```mermaid
flowchart TD
    A["Chọn mục cần quyết định"] --> B["Chia sẻ vấn đề và bằng chứng"]
    B --> C["Sản phẩm, kỹ thuật, thiết kế và kiểm thử cùng xét ví dụ"]
    C --> D{"Còn bất định trọng yếu?"}
    D -->|Có| E["Ghi câu hỏi, người phụ trách và điều kiện trả lời"]
    E --> F["Khám phá hoặc khảo sát có giới hạn"]
    F --> B
    D -->|Không| G{"Lát cắt đủ nhỏ và còn giá trị?"}
    G -->|Quá lớn| H["Chia theo hành vi có ích cho người dùng"]
    H --> C
    G -->|Không còn giá trị| I["Ghi lý do và không tiếp tục"]
    G -->|Có| J["Cập nhật quy tắc, ví dụ và phụ thuộc"]
    J --> K["Cân nhắc trong lập kế hoạch, không tự cam kết ngày giao"]
```

Nhánh quay lại là có chủ đích: thông tin khảo sát có thể đổi phạm vi hoặc thứ tự ưu tiên. Không cần đưa mọi mục qua một cuộc họp; nhóm có thể thực hiện cùng vòng quyết định này bằng trao đổi bất đồng bộ.

## 5. Sản phẩm mẫu: khách tự dời ngày giao hàng

### 5.1. Đầu vào còn mơ hồ

```text
Tiêu đề: Cho khách đổi lịch giao hàng
Mô tả: Khách cần chủ động hơn, giảm việc gọi tổng đài.
Yêu cầu: Có nút đổi lịch và thông báo thành công.
```

Mô tả này chưa trả lời được: đơn nào được đổi, đổi sang ngày nào, có đổi phí không, lịch vận hành lấy ở đâu, ai giữ suất giao và thông báo thành công phản ánh trạng thái nào.

Trong tình huống học tập này, nhóm có bằng chứng giả định từ hỗ trợ khách hàng rằng một phần khách muốn lùi ngày giao do không có người nhận. Nhóm chọn kiểm chứng khả năng **tự dời ngày giao sang ngày muộn hơn**, thay vì làm mọi hình thức đổi lịch ngay từ đầu.

**Giả thuyết sản phẩm:** nếu khách có thể tự dời ngày giao của một số đơn đủ điều kiện, họ sẽ ít phải nhờ nhân viên can thiệp, trong khi đơn vẫn có lịch giao đáng tin cậy.

Đây là giả thuyết, không phải kết luận rằng chỉ cần thêm nút là giảm được chi phí hỗ trợ.

### 5.2. Phạm vi của lát cắt đầu tiên

Sau thảo luận, nhóm thống nhất các quy tắc giả định sau:

- Chỉ phục vụ người dùng đã đăng nhập, với đơn thuộc chính tài khoản đó và địa chỉ thuộc vùng thử nghiệm.
- Đơn phải ở trạng thái đã xác nhận, chưa bàn giao cho đơn vị giao hàng và chưa từng dời ngày thành công.
- Gọi ngày giao hiện tại của đơn là **D**. Chỉ nhận xác nhận dời ngày **trước 18:00 của ngày D−1**, theo múi giờ `Asia/Ho_Chi_Minh`. Đúng 18:00 trở đi là quá hạn. Thời gian phía máy chủ là căn cứ.
- Chỉ được chọn một ngày trong **D+1, D+2, D+3** còn sức chứa. Ví dụ, D là 12/08 thì các ngày có thể chọn là 13/08, 14/08 và 15/08. Đây là ngày lịch theo múi giờ đã nêu.
- Lát cắt này không đổi địa chỉ, không đổi khung giờ trong ngày và không phát sinh thay đổi phí.
- Lịch chỉ được coi là đã đổi khi nguồn lịch dùng chung cho màn hình đơn hàng và vận hành đã ghi nhận ngày mới thành công.
- Nếu không thể xác nhận thay đổi, ngày cũ vẫn được giữ. Không giải phóng suất ngày cũ trước khi thay đổi được hoàn tất một cách an toàn.
- Thao tác gửi lại do mạng chập chờn không được tạo thêm một lần dời ngày. Hai thiết bị cùng thao tác cũng không được vượt quy tắc chỉ dời thành công một lần.

Các quy tắc về thời hạn, số lần và khoảng ngày là lựa chọn cho tình huống này, không phải thông lệ bắt buộc của thương mại điện tử.

### 5.3. Mỗi góc nhìn làm yêu cầu rõ hơn như thế nào?

**Kỹ thuật phát hiện:** dữ liệu sức chứa hiển thị có thể cũ vào lúc khách xác nhận. Vì vậy, hệ thống phải kiểm tra lại điều kiện đơn và sức chứa tại thời điểm xử lý xác nhận. Chỉ kiểm tra khi mở màn hình là không đủ.

**Thiết kế phát hiện:** nếu hiện “Đổi không thành công” ngay khi hết thời gian chờ, khách có thể tưởng lịch cũ còn hiệu lực dù máy chủ đã đổi xong. Cần có trạng thái “Đang kiểm tra kết quả” hoặc cách tải lại trạng thái có thẩm quyền trước khi kết luận.

**Kiểm thử phát hiện:** câu “trước 18 giờ” cần các ví dụ tại sát ranh giới và đúng ranh giới. Ngoài ra, việc ẩn nút không kiểm chứng được quyền truy cập; cần kiểm tra yêu cầu thay đổi một đơn không thuộc tài khoản.

**Sản phẩm phát hiện:** “đổi lịch” đang quá rộng. Dời ngày, đổi khung giờ, đổi địa chỉ và đổi phí có thể là các phần việc khác nhau. Nhóm giữ lại một luồng trọn vẹn, có giá trị để học, thay vì gom tất cả vào cùng một lần giao.

### 5.4. Luồng trải nghiệm phải bao gồm nhiều hơn màn hình thuận lợi

| Trạng thái | Điều người dùng cần biết | Hành vi cần thống nhất |
|---|---|---|
| Có thể dời ngày | Ngày đang giữ, thời hạn xác nhận và các ngày còn chỗ | Cho chọn một ngày hợp lệ |
| Đang tải lựa chọn | Hệ thống chưa tải xong dữ liệu | Không trình bày dữ liệu cũ như một cam kết giữ chỗ |
| Không có ngày còn chỗ | Hiện không có lựa chọn phù hợp | Giữ ngày cũ, giải thích rõ, cho quay lại đơn hàng |
| Đang xác nhận | Yêu cầu đang được xử lý | Ngăn thao tác lặp ở giao diện và vẫn bảo vệ tính đúng ở máy chủ |
| Lựa chọn vừa hết chỗ | Ngày được chọn không còn khả dụng khi xác nhận | Giữ ngày cũ, tải lại lựa chọn để khách chọn lại |
| Không còn đủ điều kiện | Trạng thái đơn hoặc thời hạn đã thay đổi | Hiện lý do phù hợp, không tiếp tục xác nhận bằng dữ liệu cũ |
| Chưa biết kết quả | Kết nối không cho biết chắc thay đổi đã hoàn tất hay chưa | Kiểm tra lại trạng thái; không khẳng định thất bại hoặc thành công khi chưa biết |
| Thành công | Ngày giao mới đã được ghi nhận | Hiện ngày mới nhất quán trên phần xác nhận và chi tiết đơn |

Thiết kế cần ghi cả nội dung thông báo, thứ tự tập trung khi dùng bàn phím hoặc công nghệ hỗ trợ và cách nhận biết trạng thái ngoài màu sắc. Các yêu cầu dùng được này thuộc chất lượng của luồng, không phải phần trang trí có thể bỏ mặc vì đây là phiên bản đầu.

### 5.5. Tiêu chí chấp nhận bằng các ví dụ kiểm chứng được

Tiêu chí chấp nhận mô tả điều kiện riêng của mục backlog. Có thể viết bằng bảng, câu ngắn hoặc cấu trúc Given–When–Then. Không bắt buộc dùng một cú pháp nếu nó làm nội dung khó hiểu hơn.

| Mã | Điều kiện và hành động | Kết quả mong đợi |
|---|---|---|
| AC1 | Chủ đơn mở luồng khi đơn còn đủ điều kiện | Thấy ngày hiện tại, thời hạn và các ngày hợp lệ còn sức chứa trong D+1 đến D+3 |
| AC2 | Chủ đơn xác nhận một ngày hợp lệ trước thời hạn và việc ghi nhận hoàn tất | Ngày mới xuất hiện nhất quán ở chi tiết đơn và nguồn lịch vận hành; đơn được tính là đã dời một lần |
| AC3 | Yêu cầu được xử lý tại đúng 18:00 ngày D−1 hoặc sau đó | Bị từ chối theo quy tắc thời hạn; ngày hiện tại không đổi |
| AC4 | Ngày còn chỗ lúc mở màn hình nhưng hết chỗ trước khi xác nhận được xử lý | Không ghi nhận ngày mới, không làm vượt sức chứa và không làm mất lịch cũ; khách có thể xem lựa chọn cập nhật |
| AC5 | Người dùng sửa yêu cầu để tác động đến đơn của tài khoản khác | Không thay đổi đơn, không tiết lộ thông tin đơn đó qua phản hồi |
| AC6 | Đơn đã bàn giao hoặc đã dời thành công trước lúc xác nhận được xử lý | Từ chối thay đổi; giao diện tải lại trạng thái và giải thích phù hợp |
| AC7 | Cùng một thao tác xác nhận được gửi lại | Không tạo nhiều lần thay đổi; kết quả phản ánh trạng thái đã ghi nhận của thao tác đó |
| AC8 | Hai thiết bị đồng thời yêu cầu hai ngày khác nhau cho cùng đơn | Không thể có hai lần dời thành công; kết quả sau cùng và phản hồi phải nhất quán với quy tắc một lần |
| AC9 | Giao diện hết thời gian chờ trong khi máy chủ có thể đã xử lý | Không khẳng định lịch cũ còn hiệu lực chỉ dựa vào hết thời gian chờ; có cách xác minh và hiển thị kết quả thật |
| AC10 | Không có ngày nào còn sức chứa | Không cho xác nhận một ngày tùy ý; giữ lịch hiện tại và giải thích không có lựa chọn |
| AC11 | Người dùng thao tác bằng công nghệ hỗ trợ trong luồng được hỗ trợ | Nhận biết được tên lựa chọn, trạng thái đang xử lý, lỗi và kết quả; không phải chỉ dựa vào màu |

Ví dụ cụ thể để thống nhất ranh giới thời gian:

```text
Given đơn A có ngày giao hiện tại là 12/08, còn đủ mọi điều kiện khác
And ngày 13/08 còn sức chứa
When máy chủ xử lý xác nhận dời sang 13/08 lúc 17:59:59 ngày 11/08
Then yêu cầu chưa bị loại vì thời hạn
And chỉ được báo thành công sau khi lịch mới đã được ghi nhận

Given cùng các điều kiện nghiệp vụ trên
When máy chủ xử lý xác nhận lúc 18:00:00 ngày 11/08
Then từ chối vì đã hết thời hạn
And giữ ngày giao hiện tại
```

“Chưa bị loại vì thời hạn” không đồng nghĩa với chắc chắn thành công: các kiểm tra khác như quyền, trạng thái đơn và sức chứa vẫn phải đạt. Cách viết này tránh một ví dụ vô tình phủ nhận các quy tắc còn lại.

### 5.6. Những quyết định không nên giấu trong tiêu chí chấp nhận

Tiêu chí “hỗ trợ gửi lại an toàn” chưa quy định đầy đủ cách nhận diện cùng một thao tác, thời gian lưu kết quả hoặc xử lý xung đột. Kỹ thuật cần đề xuất và ghi lại hợp đồng thích hợp; sản phẩm, thiết kế và kiểm thử cần hiểu hành vi quan sát được.

Tương tự, yêu cầu “lịch dùng chung” chỉ khả thi nếu nhóm xác định được nguồn dữ liệu có thẩm quyền và cơ chế cập nhật. Nếu hệ thống vận hành chỉ nhận dữ liệu theo lô vào cuối ngày, không được giả vờ tiêu chí “thành công tức thời” đã sẵn sàng. Nhóm phải chọn rõ một trong các hướng phù hợp:

- Thay đổi giải pháp để đáp ứng lời hứa xác nhận ngay.
- Thiết kế một luồng yêu cầu đang chờ với lời hứa khác, rồi refinement lại toàn bộ trạng thái và cách đo liên quan.
- Hoãn lát cắt này cho đến khi phụ thuộc được giải quyết.

Chuyển âm thầm từ “đã dời ngày” sang “đã gửi yêu cầu” là thay đổi ý nghĩa sản phẩm, không phải chi tiết kỹ thuật nhỏ.

### 5.7. Hồ sơ đầu ra và quyết định bàn giao

Đầu ra hoàn chỉnh của ca này là **mục backlog có thể dùng để thảo luận kế hoạch**, không phải một ứng dụng đã được triển khai. Hồ sơ gồm phạm vi ở mục 5.2, các trạng thái ở mục 5.4 và toàn bộ AC1–AC11 ở mục 5.5. Bản tóm tắt sau nối chúng với quyết định và bằng chứng cần có:

| Thành phần hồ sơ | Nội dung chốt cho lát cắt minh họa |
|---|---|
| Tên và kết quả | Khách tự dời ngày giao một lần trong vùng thử nghiệm; kiểm chứng giả thuyết giảm nhu cầu nhờ nhân viên hỗ trợ |
| Nhóm và ranh giới | Chủ đơn đã đăng nhập, đơn đủ điều kiện; D+1 đến D+3, trước 18:00 D−1 theo giờ máy chủ tại `Asia/Ho_Chi_Minh`; không đổi phí, địa chỉ, khung giờ |
| Hành vi có thể nghiệm thu | Các trạng thái ở 5.4 và AC1–AC11 là một phần của cùng hồ sơ; gửi lại, đồng thời và hết thời gian chờ đều phải có kết quả kiểm chứng được |
| Dữ liệu kiểm thử | Đơn thuộc và không thuộc tài khoản, đơn trước/đúng hạn, ngày hết chỗ khi xác nhận, hai thiết bị và tình huống mất phản hồi sau ghi nhận |
| Phụ thuộc chặn | Kỹ thuật và vận hành xác minh nguồn lịch có thẩm quyền, kiểm tra sức chứa khi xác nhận và vận hành sử dụng lịch mới; lưu kết quả xác minh cùng mục backlog |
| Quyết định tiếp theo | Chưa xác minh phụ thuộc thì giữ trạng thái bị chặn và giao người theo dõi; chỉ sau khi xác minh mới cân nhắc nhận làm, không tự hứa ngày giao |
| Đo và mở thử | Cố định định nghĩa nhóm đủ điều kiện ban đầu; đo tỷ lệ cần hỗ trợ, đối soát lịch và không vượt sức chứa; mở cho vùng thử nghiệm có người theo dõi |

Đường đi đầu-cuối: nhóm phát hiện vấn đề qua phản hồi hỗ trợ, giới hạn phạm vi, dùng các ví dụ để sửa lời hứa giao diện, ghi AC và xác minh phụ thuộc. Trong một lần thử giả định, chủ đơn A có D là 12/08 xác nhận 13/08 lúc 17:59:59 ngày 11/08; mọi kiểm tra đều đạt và nguồn lịch ghi nhận 13/08. Chi tiết đơn và vận hành cùng thấy 13/08, thao tác được tính một lần; gửi lại cùng thao tác chỉ trả kết quả đã ghi nhận. Sau khi kiểm tra các AC còn lại và chuẩn chất lượng chung, nhóm mới cân nhắc mở thử và đọc số liệu theo mục 9.

**Nhánh ngoại lệ:** nếu mất phản hồi sau khi nguồn lịch đã ghi 13/08, giao diện chưa được báo thất bại rồi hứa giữ 12/08. Nó hiển thị đang kiểm tra, đối soát và trả về 13/08 khi có bằng chứng; nếu còn chưa rõ, giữ trạng thái chưa xác định và có người theo dõi, không âm thầm tạo yêu cầu mới.

Ba lựa chọn thiết kế đáng giữ khi điều chỉnh mẫu:

1. **Giới hạn phạm vi nhưng không bỏ bảo vệ:** không đổi phí giúp giảm bất định; quyền truy cập, sức chứa và gửi lặp vẫn thuộc lát cắt vì thiếu chúng có thể làm sai lịch.
2. **Lời hứa theo nguồn có thẩm quyền:** tách đang xác nhận, chưa rõ và thành công để nội dung thiết kế không phủ nhận thực tế vận hành.
3. **Quyết định dựa trên bằng chứng liên vai trò:** kỹ thuật xác minh khả thi, thiết kế mô tả trạng thái, kiểm thử tái hiện biên và sản phẩm giữ mục tiêu; một nhãn sẵn sàng không thay thế các bằng chứng này.

## 6. Tách quy tắc, ví dụ và câu hỏi mở

Một cách làm hiệu quả là bắt đầu từ một quy tắc, tạo các ví dụ để thử quy tắc, rồi ghi những câu hỏi chưa trả lời được.

**Quy tắc:** chỉ được dời ngày một lần.

**Ví dụ để thử:**

- Khách dời thành công, mở lại đơn và muốn dời lần nữa.
- Khách bấm xác nhận hai lần vì màn hình phản hồi chậm.
- Hai điện thoại cùng thao tác trước khi một thiết bị nhận được kết quả của thiết bị kia.
- Khách bấm xác nhận, bị mất mạng, rồi mở lại ứng dụng.

**Câu hỏi có thể lộ ra:** thế nào là một lần dời thành công? Lần thử bị từ chối có tính không? Nếu một lần dời bị đội vận hành hủy vì sự cố, quyền dời của khách có được khôi phục không?

Không cần giải quyết mọi tình huống hiếm ngay trong phiên bản đầu. Tuy nhiên, nhóm phải nhận diện tình huống nào liên quan đến tính đúng của phạm vi đang làm. Quy tắc về gửi lặp và đồng thời không thể bị bỏ chỉ vì luồng giao diện không chủ động khuyến khích chúng.

### Bảng theo dõi câu hỏi mở

| Câu hỏi | Mức ảnh hưởng | Người phụ trách tìm câu trả lời | Bằng chứng hoặc quyết định cần có | Trạng thái |
|---|---|---|---|---|
| Nguồn sức chứa có kiểm tra được tại lúc xác nhận không? | Chặn lời hứa không vượt sức chứa | Đại diện kỹ thuật | Hợp đồng tích hợp và kết quả khảo sát | Mở |
| Có cần gửi thêm thông báo đẩy không? | Có thể tách khỏi luồng cốt lõi | Sản phẩm và thiết kế | Lý do người dùng cần thông báo ngoài màn hình đơn | Chưa quyết định |
| Vận hành có dùng ngay lịch đã cập nhật không? | Chặn lời hứa giao theo ngày mới | Đại diện vận hành | Xác nhận quy trình và nguồn lịch | Mở |

Trong công việc thật, cần điền người cụ thể và thời điểm dự kiến trả lời. Các vai trò trong bảng chỉ minh họa cách phân công. Một câu hỏi chặn lời hứa cốt lõi chưa đóng thì không nên bị che đi bằng một nhãn “đã refinement”.

## 7. Chia nhỏ theo giá trị và rủi ro

### 7.1. Lát cắt dọc và công việc theo lớp

Chia “làm cơ sở dữ liệu”, “làm API”, “làm giao diện” có thể hữu ích cho tổ chức công việc nội bộ. Nhưng ba đầu việc này riêng rẽ chưa cho người dùng dời được ngày giao và chưa kiểm chứng được giả thuyết sản phẩm.

Một **lát cắt dọc** đi qua các phần cần thiết để tạo ra một hành vi dùng được từ đầu đến cuối. Với ví dụ trên, có thể giới hạn theo:

- Một vùng giao hàng đã có nguồn lịch và quy trình vận hành phù hợp.
- Một nhóm đơn có cùng chính sách, không phát sinh tính lại phí.
- Chỉ dời ngày, chưa đổi khung giờ hoặc địa chỉ.
- Một nhóm người dùng thử nghiệm có thể hỗ trợ và theo dõi được.

Lát cắt nhỏ vẫn cần kiểm tra quyền, xử lý trạng thái lỗi và bảo vệ tính đúng của dữ liệu trong phạm vi được mở. “Phiên bản đầu” không phải lý do bỏ các điều kiện an toàn cơ bản.

### 7.2. Khi nào cần một mục khảo sát riêng?

Một **spike** là công việc khảo sát có giới hạn để giảm bất định, không phải tên gọi khác của một tính năng chưa biết làm thế nào.

Ví dụ:

```text
Câu hỏi:
Nguồn lịch hiện tại có thể xác nhận thay đổi ngày và kiểm tra sức chứa
mà không tạo lịch mâu thuẫn khi có yêu cầu đồng thời không?

Giới hạn:
Khảo sát hợp đồng tích hợp và một thử nghiệm kỹ thuật trong môi trường thử.
Thời lượng tối đa do nhóm thống nhất trước khi bắt đầu.

Đầu ra:
- Các bảo đảm thực tế và giới hạn đã xác minh.
- Phương án khả thi cùng hệ quả với trải nghiệm.
- Điều chưa xác minh và quyết định cần đưa ra tiếp theo.

Không phải đầu ra:
Một luồng được coi là sẵn sàng đưa cho khách chỉ vì thử nghiệm chạy được.
```

Spike kết thúc bằng kiến thức và một quyết định tiếp theo. Nếu hết thời lượng mà chưa có câu trả lời, ghi lại điều đã biết và quyết định có đầu tư tiếp hay đổi hướng. Không kéo dài vô hạn dưới một tên ticket cũ.

### 7.3. Ước lượng sau khi đã hiểu phạm vi đủ dùng

Ước lượng hữu ích khi những người thực hiện có cùng hình dung về công việc. Nếu đánh giá khác nhau nhiều, hãy hỏi nguyên nhân trước khi tính trung bình hay bỏ phiếu lại.

Các nguyên nhân thường gặp:

- Một người đang tính cả thông báo đẩy, người khác chỉ tính màn hình chi tiết đơn.
- Một người biết hệ thống sức chứa chưa hỗ trợ kiểm tra khi xác nhận.
- Người kiểm thử đang tính cả dữ liệu và môi trường để thử đồng thời, trong khi người khác chỉ tính luồng thuận lợi.
- Thiết kế chưa tính trường hợp không có ngày còn chỗ.

Ghi rõ giả định và phần việc bao gồm trong ước lượng. Không đổi trực tiếp một số điểm ước lượng thành ngày giao cố định nếu chưa xem năng lực thực tế, phụ thuộc và bất định của nhóm.

## 8. Tiêu chí chấp nhận, chất lượng chung và mức đủ rõ

Ba khái niệm dưới đây có liên quan nhưng không thay thế nhau:

| Khái niệm | Mục đích | Ví dụ |
|---|---|---|
| Tiêu chí chấp nhận của mục | Xác định hành vi cụ thể mà phần việc phải đáp ứng | Không dời ngày sau mốc 18:00 ngày D−1 |
| Chuẩn hoàn thành chung của nhóm | Xác định mức chất lượng chung trước khi coi công việc hoàn tất | Đã được kiểm thử phù hợp, rà soát, triển khai và có khả năng quan sát theo thỏa thuận |
| Thỏa thuận về mức đủ rõ trước khi nhận làm | Giúp nhóm biết mục nào có thể cân nhắc đưa vào kế hoạch | Có mục tiêu, ví dụ, phạm vi và phụ thuộc trọng yếu đã được xử lý hoặc có phương án rõ |

Một số nhóm gọi thỏa thuận cuối là **Definition of Ready**. Đây nên là công cụ hợp tác tùy bối cảnh, không phải cổng phê duyệt cứng nhắc để chuyển lỗi giữa các vai trò. Nhóm vẫn có thể nhận một việc khẩn cấp với bất định đã được chỉ rõ và phương án kiểm soát phù hợp.

### Kiểm tra mức đủ rõ bằng các câu hỏi

- Có nói được ai hưởng lợi và kết quả mong muốn trong vài câu không?
- Có phân biệt bằng chứng với giả định không?
- Có cùng hiểu phạm vi vào và ngoài không?
- Có ví dụ cho luồng chính, tình huống không hợp lệ và một rủi ro đáng kể không?
- Có cách quan sát kết quả để kiểm thử được không?
- Phụ thuộc cốt lõi đã có người chịu trách nhiệm và phương án xử lý chưa?
- Người thực hiện có thể giải thích cách tiếp cận và bất định còn lại không?
- Phần việc có đủ nhỏ để tạo phản hồi hữu ích sớm không?

“Đã có thiết kế” hay “đã có ước lượng” không đủ để trả lời toàn bộ các câu hỏi này.

### Yêu cầu phi chức năng phải có điều kiện đo

Tránh dùng các câu như “nhanh”, “an toàn tuyệt đối” hay “chịu tải tốt” mà không có bối cảnh. Nếu tốc độ xử lý là ràng buộc quan trọng, nhóm cần thống nhất loại thao tác, tải, môi trường, thước đo và ngưỡng.

Ví dụ về cách làm rõ, với con số minh họa cần được nhóm xác nhận:

> Với yêu cầu xác nhận hợp lệ trong môi trường thử có dữ liệu và tải đã thống nhất, 95% phản hồi hoàn tất trong 2 giây. Đo từ lúc dịch vụ nhận yêu cầu đến lúc gửi phản hồi, không bao gồm thời gian mạng của thiết bị. Ngoài ra cần kiểm tra trải nghiệm chờ và kết quả chưa xác định ở giao diện.

Ngưỡng đó không tự bảo đảm mọi người dùng đều thấy giao diện phản hồi trong 2 giây. Nhóm cần tách độ trễ dịch vụ khỏi độ trễ đầu cuối nếu cả hai đều quan trọng.

## 9. Kết nối refinement với kiểm thử, đo lường và ra mắt

### 9.1. Chuẩn bị kiểm thử từ các rủi ro

Không nhất thiết biến mọi ví dụ trong refinement thành một kịch bản kiểm thử thủ công dài. Chọn cách kiểm tra ở lớp thích hợp:

- Các quy tắc thời gian và điều kiện đơn có thể được kiểm tra tự động ở nơi xử lý quy tắc.
- Quyền tác động đến đơn, gửi lặp và tranh chấp sức chứa cần kiểm tra ở phía dịch vụ hoặc lớp tích hợp thích hợp, không chỉ qua nút bấm.
- Nội dung thông báo, tập trung bàn phím và khả năng hiểu trạng thái cần đánh giá ở giao diện.
- Sự nhất quán với lịch vận hành cần một kiểm tra tích hợp hoặc đầu cuối phù hợp.

Ghi những nhu cầu thực tế như tài khoản thử, đơn ở từng trạng thái, cách kiểm soát thời gian thử và dữ liệu sức chứa. Nếu không tạo được tình huống hết chỗ đúng lúc xác nhận, tiêu chí có thể rõ về mặt câu chữ nhưng vẫn khó kiểm chứng.

### 9.2. Đo thành công sản phẩm khác với đếm thao tác

Số lượt bấm “Dời ngày” chỉ cho thấy một thao tác xảy ra. Nó không chứng minh khách đã tự giải quyết được vấn đề.

Với tình huống minh họa, nhóm có thể theo dõi:

- **Kết quả chính:** tỷ lệ đơn cần nhân viên can thiệp để dời ngày trong nhóm đơn đủ điều kiện ban đầu.
- **Chỉ số chẩn đoán:** tỷ lệ đơn dời thành công trong số đơn đã bắt đầu luồng; tỷ lệ bị từ chối vì quá hạn, hết chỗ hoặc không còn đủ điều kiện.
- **Chỉ số bảo vệ:** số trường hợp lịch hiển thị không khớp lịch vận hành, số yêu cầu làm vượt sức chứa và số lần khách liên hệ lại vì không hiểu kết quả.

Cần định nghĩa rõ “đủ điều kiện ban đầu” tại thời điểm đưa đơn vào nhóm theo dõi. Nếu loại đơn khỏi mẫu số ngay sau khi đã dời thành công, chính hành vi thành công sẽ làm mẫu số thay đổi và gây sai lệch cách đọc.

Ví dụ giả định: trước thử nghiệm có 120 đơn cần nhân viên hỗ trợ trong 500 đơn thuộc một nhóm đủ điều kiện được xác định nhất quán, tương đương 24%. Nhóm đặt mục tiêu thử nghiệm là không quá 18% với cùng định nghĩa nhóm và cùng thời gian theo dõi cho mỗi đơn. Nếu nhóm mới cũng có 500 đơn, 18% tương ứng 90 đơn; nếu quy mô khác, phải tính lại theo tỷ lệ, không giữ nguyên ngưỡng 90 đơn.

Sự giảm từ 24% xuống một tỷ lệ thấp hơn chưa tự chứng minh quan hệ nhân quả. Mùa vụ, thành phần khách và thay đổi vận hành có thể tác động. Thiết kế so sánh và giới hạn của kết luận cần được làm rõ trước khi tuyên bố tính năng tạo ra hiệu quả.

### 9.3. Sự kiện đo lường cũng cần được refinement

Có thể bắt đầu từ những sự kiện minh họa:

```text
reschedule_started
reschedule_submitted
reschedule_succeeded
reschedule_rejected
```

Cần thống nhất:

- Mỗi sự kiện phát ở thời điểm nào và bên nào là nguồn đáng tin.
- Phân biệt kết quả nghiệp vụ đã xác nhận với việc giao diện chỉ nhận được phản hồi.
- Cách tránh đếm lặp khi người dùng tải lại hoặc gửi lại yêu cầu.
- Mã lý do từ chối có cấu trúc để phân tích, thay vì suy luận từ câu thông báo.
- Dữ liệu nào thực sự cần cho phân tích, ai được truy cập và thời gian lưu phù hợp. Không gửi địa chỉ hay nội dung đơn đầy đủ chỉ vì tiện gỡ lỗi.

Một sự kiện thành công do giao diện phát có thể bị mất khi thiết bị ngắt mạng. Do đó, cách đếm kết quả cần dựa vào nguồn ghi nhận đáng tin hoặc có cách đối soát phù hợp.

### 9.4. Ra mắt có kiểm soát là một phần của khả năng thực hiện

Trước khi đưa vào kế hoạch, cần biết việc mở cho vùng thử nghiệm được kiểm soát bằng cách nào, ai theo dõi vấn đề và trường hợp nào phải dừng nhận yêu cầu mới.

Tắt khả năng dời ngày không được làm mất những thay đổi đã xác nhận. Nếu triển khai gặp lỗi, phương án giảm thiểu phải bảo toàn lịch giao đúng và cho phép tra cứu các yêu cầu đang chưa rõ kết quả. Đây là đầu vào cho thiết kế vận hành và kế hoạch ra mắt, không phải lý do để mở rộng một mục backlog thành toàn bộ chương trình phát hành.

## 10. Cách điều phối khi các bên chưa thống nhất

### “Việc này rất đơn giản, cứ làm rồi tính”

Hỏi cụ thể: “Điều gì xảy ra nếu ngày vừa chọn hết chỗ trong lúc xác nhận?” Một ví dụ thực tế thường giúp nhóm thấy bất định tốt hơn tranh luận chung về độ phức tạp.

Nếu rủi ro nhỏ và có thể đảo ngược, nhóm có thể chấp nhận học trong khi làm. Nếu rủi ro làm sai lịch vận hành hoặc lộ dữ liệu đơn, phải có cách kiểm soát trước khi mở cho người dùng.

### “Thiết kế đã chốt nên không sửa được nữa”

Tách phần đã quyết định về mục tiêu khỏi giải pháp chưa được kiểm chứng. Nêu xung đột bằng hành vi: “Thông báo này nói đã đổi ngày, nhưng lúc đó hệ thống mới chỉ nhận yêu cầu.” Sau đó cùng chọn phương án có lời hứa nhất quán.

### “Kiểm thử nghĩ ra quá nhiều trường hợp”

Xếp trường hợp theo tác động và khả năng xảy ra. Phân biệt trường hợp liên quan trực tiếp đến phạm vi với phần mở rộng có thể để sau. Không loại một trường hợp chỉ vì nó bất tiện để triển khai hoặc tái hiện.

### “Muốn ước lượng chính xác thì phải đặc tả hết”

Nhóm cần đủ hiểu biết để ra quyết định, không cần loại bỏ mọi bất định. Ghi phần còn chưa biết, giới hạn phạm vi, dùng khoảng dự báo phù hợp hoặc khảo sát có giới hạn. Một con số rất cụ thể không làm một giả định chưa kiểm chứng trở nên đáng tin.

### “Mọi người đều đồng ý rồi”

Mời mỗi góc nhìn diễn đạt lại một tình huống: “Khi mạng ngắt sau xác nhận, khách thấy gì và lịch nào có hiệu lực?” Nếu các câu trả lời khác nhau, sự đồng thuận trước đó chưa phải hiểu biết chung.

## Lỗi thường gặp và cách sửa

Những dấu hiệu dưới đây là lỗi trong cách tổ chức refinement. Mỗi cách sửa cần được đưa vào phiên làm việc hoặc mục backlog cụ thể, thay vì chỉ nhắc mọi người “trao đổi kỹ hơn”.

| Dấu hiệu | Hệ quả | Cách điều chỉnh |
|---|---|---|
| PM đọc ticket, mọi người im lặng rồi ước lượng | Giả định khác nhau chỉ lộ khi bắt đầu làm | Gửi ngữ cảnh trước, hỏi theo tình huống và mời từng góc nhìn phản biện |
| Chỉ xem luồng thành công | Lỗi, quyền và trạng thái chưa xác định bị phát hiện muộn | Thêm ít nhất một tình huống không hợp lệ và một rủi ro quan trọng |
| Thảo luận cách đặt tên lớp quá sớm | Mất kết nối với vấn đề và phạm vi | Ghi chủ đề kỹ thuật chi tiết để xử lý tiếp, quay về hành vi và ràng buộc |
| Mọi phụ thuộc đều ghi “sẽ xử lý” | Mục có vẻ sẵn sàng nhưng chưa thể giao giá trị | Ghi bên phụ trách, điều kiện hoàn thành và ảnh hưởng nếu chưa có |
| Không cập nhật mô tả sau họp | Người vắng mặt làm theo phiên bản cũ | Hợp nhất quyết định vào một nguồn yêu cầu chính |
| Tích lũy thật nhiều mục đã refinement | Chi tiết lỗi thời, lãng phí công sức | Duy trì lượng việc được làm rõ vừa đủ cho quyết định sắp tới |
| Dùng nhãn đủ rõ để ép nhận việc | Rủi ro bị che đi, chất lượng trao đổi giảm | Cho phép trả mục về làm rõ khi xuất hiện thông tin mới |
| Đo chất lượng bằng số ticket đi qua cuộc họp | Khuyến khích thông qua nhanh thay vì hiểu đúng | Xem nguyên nhân làm lại, câu hỏi chặn muộn và kết quả sản phẩm |

Các dấu hiệu cải thiện có thể gồm ít phải làm lại do hiểu sai, phụ thuộc được phát hiện sớm hơn và thời gian chờ quyết định ngắn hơn. Không đặt mục tiêu “không bao giờ có câu hỏi sau refinement”, vì nhóm vẫn sẽ học thêm trong khi thực hiện.

## Bài thực hành

Các bài độc lập dưới đây dùng dữ kiện giả định. Giải theo thông tin từng bài; không mang quy tắc dời ngày của sản phẩm mẫu sang sản phẩm khác.

### Bài 1. Phân loại thông tin trước buổi refinement

Nhóm làm ứng dụng chi tiêu ghi bốn mẩu thông tin:

- A: Báo cáo phải cộng các khoản chi có ngày thuộc tháng được chọn.
- B: Tháng 6 có hai khoản chi 120.000 đồng và 80.000 đồng thì tổng là 200.000 đồng, chưa có hoàn tiền.
- C: Khoản hoàn tiền có trừ vào tổng không, và trừ theo tháng chi hay tháng hoàn?
- D: Muốn tính hoàn tiền cần dữ liệu từ hệ thống thanh toán; bên cung cấp chưa xác nhận dữ liệu sẵn có.

**Đầu ra:** Lập bảng phân loại A–D thành quy tắc, ví dụ, câu hỏi mở hoặc phụ thuộc; giải thích mỗi lựa chọn. Giao vai trò phụ trách bước tiếp theo cho C và D, nêu điều kiện để đóng từng việc. Không tự quyết chính sách hoàn tiền.

### Bài 2. Làm rõ ngoại lệ khi đặt chỗ workshop

Một workshop còn đúng một chỗ; mỗi tài khoản được có tối đa một chỗ xác nhận. Sổ đặt chỗ phía dịch vụ là nguồn có thẩm quyền; chỉ báo thành công sau khi sổ đã ghi nhận. Gửi lại cùng thao tác không tạo chỗ thứ hai. Hai tài khoản có thể cùng nhìn thấy chỗ cuối; mất phản hồi không chứng minh việc ghi nhận thất bại.

**Đầu ra:** Viết bốn tiêu chí Given–When–Then cho: đặt hợp lệ thành công, hai tài khoản tranh chỗ cuối, gửi lại cùng thao tác, mất phản hồi sau khi gửi. Với mỗi tiêu chí, ghi kết quả có thể quan sát và góc nhìn cần tham gia xác minh. Không tự chọn tài khoản thắng cuộc khi chưa có dữ kiện.

### Bài 3. Chia lát cắt và giới hạn khảo sát

Ứng dụng đọc bài có đề xuất “lưu bài để đọc lại, gắn thẻ, đồng bộ nhiều thiết bị và xuất PDF”. Trong 12 cuộc phỏng vấn giả định, 9 người cần tìm lại bài đã lưu; chưa có bằng chứng nhu cầu PDF hay nhiều thiết bị. Ở thử nghiệm đầu, người dùng đã đăng nhập, có kết nối và bài luôn còn truy cập được. Nhóm chưa biết dịch vụ hiện tại có lưu trạng thái theo tài khoản qua lần đăng nhập sau không. Phạm vi này không yêu cầu đọc ngoại tuyến.

**Đầu ra:** Chọn một lát cắt dọc đầu-cuối, nêu vào/ngoài phạm vi và ít nhất ba tiêu chí chấp nhận; tách một khảo sát có câu hỏi, giới hạn một buổi làm việc, đầu ra và quyết định nếu chưa giải được. Phân vai sản phẩm, kỹ thuật, thiết kế, kiểm thử; không coi ba việc cơ sở dữ liệu/API/giao diện là ba lát cắt giá trị.

### Bài 4. Một thay đổi nhỏ làm lộ khoảng trống lớn

Dùng chính tình huống dời ngày ở trên. Trong buổi refinement tiếp theo, có đề xuất:

> Cho phép khách đổi sang bất kỳ ngày nào có chỗ. Nếu ngày đó có phí cao hơn thì báo sau, nhưng vẫn hiện thành công trước để khách yên tâm.

Giả định **chưa có quyết định** về cách tính, thu hoặc thông báo phần phí chênh lệch. Không coi đề xuất này là phạm vi đã được phê duyệt.

Hãy làm bốn việc:

1. Nêu ít nhất bốn câu hỏi cần làm rõ từ góc nhìn sản phẩm, kỹ thuật, thiết kế và kiểm thử.
2. Chỉ ra quy tắc đã thống nhất nào bị đề xuất làm thay đổi.
3. Chọn đầu ra phù hợp cho refinement: nhận làm ngay, giữ lát cắt cũ và khảo sát đề xuất, hay loại bỏ mọi khả năng đổi ngày. Giải thích bằng giá trị và rủi ro.
4. Viết lại một tiêu chí chấp nhận để không có thông báo thành công gây hiểu sai trong lát cắt hiện tại.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở gợi ý cho Bài 1–4 sau khi tự giải</summary>

**Bài 1.** A là quy tắc vì mô tả cách tính áp dụng chung. B là ví dụ kiểm tra quy tắc bằng hai khoản cụ thể: 120.000 + 80.000 = 200.000 đồng. C là câu hỏi mở, không được điền thành chính sách đã chốt. D là phụ thuộc vì thiếu dữ liệu cần thiết cho một khả năng đang cân nhắc. Sản phẩm làm việc với bên phụ trách nghiệp vụ để chốt C thành quy tắc có ví dụ theo tháng; kỹ thuật làm việc với hệ thống thanh toán để đóng D bằng hợp đồng dữ liệu và xác minh dữ liệu mẫu. Chưa có các kết quả đó thì giữ rõ phần hoàn tiền chưa đủ cơ sở nhận làm, thay vì mặc định trừ vào tháng thuận tiện cho kỹ thuật.

**Bài 2.** Bốn tiêu chí có thể viết:

| Mã | Given – When – Then | Góc nhìn xác minh |
|---|---|---|
| 2.1 | Given tài khoản chưa có chỗ và sổ còn một chỗ; When yêu cầu hợp lệ được ghi nhận; Then sổ có một đặt chỗ của tài khoản, số chỗ còn lại là 0 và giao diện mới báo thành công | Kỹ thuật và kiểm thử đối soát sổ; thiết kế kiểm tra nội dung kết quả |
| 2.2 | Given A và B cùng thấy chỗ cuối; When cả hai xác nhận đồng thời; Then chỉ tối đa một tài khoản được ghi nhận, không vượt sức chứa; tài khoản không được ghi nhận thấy kết quả hết chỗ | Sản phẩm chốt ý nghĩa lời hứa; kỹ thuật và kiểm thử tạo tình huống đồng thời |
| 2.3 | Given thao tác X đã tạo một đặt chỗ cho A; When X được gửi lại; Then vẫn chỉ có một đặt chỗ và phản hồi phản ánh kết quả X đã có | Kỹ thuật xác định cùng thao tác; kiểm thử đối soát số bản ghi và phản hồi |
| 2.4 | Given đã gửi xác nhận nhưng không nhận được phản hồi; When giao diện hết thời gian chờ; Then hiển thị đang kiểm tra, xác minh với sổ và chỉ kết luận thành công/hết chỗ khi có kết quả đáng tin; nếu chưa xác minh được thì giữ trạng thái chưa rõ | Thiết kế mô tả trạng thái chờ; kỹ thuật và kiểm thử mô phỏng mất phản hồi |

Sổ đặt chỗ quyết định kết quả nghiệp vụ, không phải số lần bấm nút. Các tiêu chí không ấn định A hay B thắng vì đề bài không quy định thứ tự xử lý; chúng kiểm chứng bất biến không vượt một chỗ.

**Bài 3.** Lát cắt hợp lý: lưu, xem danh sách và bỏ lưu bài cho tài khoản trên một thiết bị khi có mạng. Ngoài phạm vi: thẻ, PDF, đồng bộ nhiều thiết bị và đọc ngoại tuyến. Ba tiêu chí tối thiểu: (1) từ bài chưa lưu, bấm lưu và nhận xác nhận thì bài xuất hiện đúng một lần trong danh sách của tài khoản; (2) đăng xuất rồi đăng nhập lại cùng tài khoản trên thiết bị thử thì bài đã lưu vẫn có trong danh sách sau khi tải dữ liệu thành công; (3) bỏ lưu được xác nhận thì bài biến mất khỏi danh sách và có thể lưu lại. Cần bổ sung trạng thái lỗi không báo đã lưu khi chưa ghi nhận và kiểm tra không thấy danh sách của tài khoản khác. Lát cắt đi qua lưu trữ, dịch vụ và giao diện để người dùng tìm lại bài, không tách ba lớp thành ba giá trị độc lập.

Khảo sát: “Dịch vụ có lưu và truy xuất danh sách theo đúng tài khoản qua lần đăng nhập sau không?” Giới hạn một buổi, kiểm tra hợp đồng hiện có và một thử nghiệm bằng tài khoản/dữ liệu thử; không triển khai tính năng người dùng thật. Đầu ra là khả năng đã xác minh, giới hạn và phương án. Nếu chưa giải được thì ghi lý do, giữ chặn phần phụ thuộc và quyết định đầu tư tiếp hay đổi giải pháp, không tự gắn nhãn đủ rõ. Sản phẩm giữ mục tiêu tìm lại bài và quyết định phạm vi; kỹ thuật khảo sát; thiết kế mô tả trạng thái lưu/danh sách/lỗi; kiểm thử chuẩn bị trường hợp lưu lặp, đăng nhập lại và khác tài khoản. Như vậy câu trả lời phản ánh bằng chứng 9/12 chứ không mở toàn bộ đề xuất.

**Bài 4.** Không cần có đúng cùng câu chữ, nhưng câu trả lời nên chạm đến các điểm sau:

- **Sản phẩm:** khách có thực sự cần phạm vi ngày rộng hơn không, mức phí có thể làm thay đổi quyết định của họ như thế nào, và lợi ích có xứng đáng với độ phức tạp thêm vào không?
- **Kỹ thuật:** ngày hợp lệ, nguồn tính phí và thời điểm giữ chỗ được xác định ra sao; khi thu phí không thành công thì lịch nào có hiệu lực?
- **Thiết kế:** khách có được thấy tổng phí và đồng ý trước khi xác nhận không; trạng thái “đang xử lý” khác “đã đổi” thế nào?
- **Kiểm thử:** các trường hợp phí thay đổi, mất kết nối và xác nhận lặp có cho kết quả nhất quán không?
- Đề xuất thay đổi cả khoảng ngày D+1 đến D+3, điều kiện không đổi phí và ý nghĩa của thông báo thành công. Đây không phải chỉnh sửa câu chữ nhỏ.
- Với dữ kiện hiện có, giữ lát cắt không đổi phí và tách việc tìm hiểu đề xuất là lựa chọn có cơ sở. Không cần dừng mọi khả năng dời ngày chỉ vì một mở rộng chưa rõ.

Một tiêu chí phù hợp cho lát cắt hiện tại:

```text
Khi khách xác nhận một ngày hợp lệ không làm thay đổi phí,
chỉ hiển thị đã dời ngày sau khi nguồn lịch có thẩm quyền ghi nhận thành công.
Nếu kết quả chưa xác định, hiển thị trạng thái đang kiểm tra kết quả;
không dùng thông báo thành công để thay cho trạng thái chưa biết.
```

</details>

## Câu hỏi tự kiểm tra

1. Một mục đã được refinement và ước lượng có đương nhiên được cam kết giao trong kỳ tới không? Vì sao?
2. Tiêu chí chấp nhận và chuẩn hoàn thành chung khác nhau thế nào? Điều gì xảy ra nếu chỉ đạt một bên?
3. Vì sao kiểm thử cần tham gia trước khi nhóm bắt đầu xây tính năng, thay vì chỉ nhận kịch bản đã chốt?
4. Vì sao đếm số ticket được thông qua không đủ đánh giá chất lượng refinement? Nêu một tín hiệu hữu ích hơn.
5. Nếu nguồn lịch vận hành chỉ cập nhật cuối ngày, nhóm có được giữ nguyên lời hứa “đã dời ngày ngay” chỉ bằng đổi câu chữ trên màn hình không?
6. Vì sao phải giữ định nghĩa nhóm đơn đủ điều kiện ban đầu khi đo tỷ lệ cần hỗ trợ? Điều gì sai nếu loại đơn ngay sau khi tự dời thành công?

<details>
<summary>Mở gợi ý cho Câu hỏi 1–6</summary>

1. **Không.** Refinement tạo hiểu biết và thông tin ước lượng, còn lựa chọn kế hoạch phải xét mục tiêu, năng lực, thứ tự ưu tiên và phụ thuộc thực tế. Thông tin mới cũng có thể làm mục không còn đáng làm.
2. **Tiêu chí chấp nhận mô tả hành vi riêng; chuẩn hoàn thành mô tả chất lượng chung.** Đúng hành vi nhưng chưa đạt chất lượng thì chưa hoàn tất; đạt các kiểm tra chất lượng chung mà sai hành vi yêu cầu cũng chưa đáp ứng mục backlog. Không dùng nhãn đủ rõ thay cho cả hai.
3. **Để dùng ví dụ và rủi ro làm rõ yêu cầu khi còn dễ sửa.** Kiểm thử có thể phát hiện thời điểm ranh giới, thiếu dữ liệu thử hoặc kết quả chưa xác định, qua đó giúp thiết kế và kỹ thuật chọn lời hứa khả thi thay vì phát hiện mâu thuẫn sau khi xây.
4. **Số ticket đo lượng đi qua, không đo mức hiểu chung.** Một tín hiệu tốt hơn là nguyên nhân làm lại do hiểu sai có giảm hay không, hoặc phụ thuộc chặn có được phát hiện trước khi nhận việc không; phải xem bối cảnh và nội dung, không chỉ thay bằng một chỉ số đếm mới.
5. **Không.** Phải xác minh/chỉnh giải pháp để bảo đảm lịch mới có hiệu lực, hoặc thống nhất luồng chờ với tiêu chí và cách đo mới, hoặc hoãn vì phụ thuộc. Đổi nhãn không thể làm cho lịch vận hành đã thay đổi.
6. **Để mẫu số không bị kết quả của tính năng làm thay đổi tùy tiện.** Loại đơn thành công khiến nhóm còn lại lệch về đơn chưa giải quyết được; tỷ lệ cần hỗ trợ có thể bị méo. Cần cùng định nghĩa nhóm và cùng thời gian theo dõi để so sánh, nhưng ngay cả vậy vẫn phải xét yếu tố gây nhiễu trước khi kết luận nhân quả.

</details>

## Checklist nghiệm thu

- [ ] Mục backlog nêu rõ người dùng, vấn đề và kết quả cần thay đổi; bằng chứng có nguồn, giới hạn hoặc nhãn giả định.
- [ ] Phạm vi vào/ngoài được viết thành hành vi; lát cắt tạo được giá trị đầu-cuối thay vì chỉ hoàn tất một lớp kỹ thuật.
- [ ] Cả bốn góc nhìn sản phẩm, kỹ thuật, thiết kế và kiểm thử đã phản biện phần liên quan, không chỉ có chữ đồng ý.
- [ ] Quy tắc đã chốt, ví dụ và câu hỏi mở nằm ở các phần phân biệt được; câu hỏi chặn có người phụ trách, điều kiện đóng và mốc xem lại.
- [ ] Tiêu chí chấp nhận có điều kiện và kết quả quan sát được cho luồng chính, không hợp lệ và rủi ro lớn nhất.
- [ ] Ranh giới thời gian, múi giờ và nguồn thời gian được chốt nếu hành vi phụ thuộc thời hạn; có dữ liệu thử sát và đúng ranh giới.
- [ ] Quyền truy cập, gửi lặp, yêu cầu đồng thời và mất phản hồi được xử lý hoặc có lý do rõ khi không áp dụng.
- [ ] Thiết kế phân biệt đang xử lý, chưa rõ, bị từ chối và thành công; không chỉ dùng màu sắc để truyền trạng thái.
- [ ] Phụ thuộc nguồn dữ liệu/vận hành được xác minh trước khi gắn nhãn đủ rõ; khảo sát còn mở có giới hạn và quyết định tiếp theo.
- [ ] Có dữ liệu, môi trường và cách đối soát để kiểm chứng tiêu chí; ước lượng ghi rõ phạm vi và giả định thay vì tự đổi thành ngày giao.
- [ ] Cách đo nêu nhóm theo dõi, mẫu số, thời gian và chỉ số bảo vệ; dữ liệu phân tích chỉ thu ở mức cần thiết.
- [ ] Quyết định mới nhất đã cập nhật vào một nguồn yêu cầu chính; có điều kiện mở thử/dừng nhận mới mà vẫn bảo toàn kết quả đã xác nhận.

## 11. Ghi nhớ khi áp dụng

Refinement tốt giúp nhóm trả lời ba câu hỏi: **vì sao đáng làm, người dùng sẽ trải nghiệm điều gì, và điều gì chứng minh phần việc hoạt động đúng**. Kỹ thuật, thiết kế và kiểm thử cùng làm rõ câu trả lời ngay từ khi yêu cầu còn có thể thay đổi với chi phí thấp.

Trước khi kết thúc một lượt refinement, hãy kiểm tra:

- Mục tiêu và bằng chứng đã rõ, giả định vẫn được ghi là giả định.
- Phạm vi đủ nhỏ nhưng tạo ra một hành vi trọn vẹn có giá trị.
- Quy tắc, ví dụ, trạng thái lỗi và phụ thuộc trọng yếu được hiểu chung.
- Câu hỏi chưa đóng có người phụ trách và quyết định tiếp theo.
- Mục backlog đã được cập nhật; mức đủ rõ không bị nhầm với cam kết giao hàng.

Khi thông tin mới xuất hiện, refinement tiếp tục. Khả năng điều chỉnh hiểu biết chung quan trọng hơn việc giữ một đặc tả ban đầu trông có vẻ hoàn hảo.

## Tài liệu tham khảo

- [The Scrum Guide — Scrum Guides](https://scrumguides.org/scrum-guide.html?lang=en): Tra mục Product Backlog về refinement, mức chi tiết và trách nhiệm ước lượng; mục Definition of Done để phân biệt chuẩn chất lượng chung với tiêu chí riêng của một mục.
- [Example Mapping — Cucumber](https://cucumber.io/docs/bdd/example-mapping/): Tra cách cộng tác quanh quy tắc, ví dụ và câu hỏi chưa có đáp án để hình thành hiểu biết chung trước khi triển khai.
- [Backlog Refinement — Agile Alliance](https://agilealliance.org/glossary/backlog-refinement/): Tra mục đích rà soát, làm rõ và cập nhật backlog; dùng để kiểm tra refinement có phục vụ quyết định sắp tới hay chỉ tạo thêm thủ tục.
