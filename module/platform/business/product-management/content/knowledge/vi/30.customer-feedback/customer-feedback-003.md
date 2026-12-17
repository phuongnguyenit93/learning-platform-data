# Phân biệt yêu cầu tính năng với nhu cầu phía sau yêu cầu

> **Trọng tâm bài học:** Tách giải pháp khách hàng đề nghị khỏi công việc, trở ngại và kết quả họ cần đạt trong một bối cảnh cụ thể. **Nguyên tắc cốt lõi:** Giữ nguyên lời phản hồi làm bằng chứng, đánh dấu diễn giải là giả thuyết và kiểm chứng trước khi cam kết một tính năng; không gạt bỏ đề xuất nếu nó phản ánh ràng buộc đã được xác nhận.

## Mục tiêu học tập

- Phân loại một phản hồi thành bối cảnh, công việc, trở ngại, kết quả, ràng buộc và giải pháp đề nghị.
- Viết một giả thuyết nhu cầu đủ cụ thể để kiểm chứng nhưng chưa khóa vào một tính năng.
- Soạn câu hỏi trung lập về tình huống đã xảy ra để phân biệt các giả thuyết cạnh tranh.
- Thiết kế hồ sơ quyết định có liên kết bằng chứng, phương án, phép thử và điều kiện ngoại lệ.
- Chọn chỉ số kết quả và chỉ số bảo vệ, đồng thời phản hồi trạng thái mà không hứa vượt quyết định của nhóm.

Một khách hàng viết: “Hãy thêm nút xuất Excel.” Đây là thông tin có giá trị, nhưng chưa đủ để kết luận sản phẩm cần một nút xuất Excel. Người đó có thể cần đối soát giao dịch, gửi số liệu cho cấp trên, nhập dữ liệu vào hệ thống khác hoặc lưu bằng chứng cho một bước phê duyệt. Mỗi nhu cầu có thể dẫn tới một giải pháp khác nhau.

Trong quản lý sản phẩm, nhiệm vụ của người tiếp nhận phản hồi là giữ nguyên điều khách hàng đã nói, tìm hiểu việc họ đang cố hoàn thành và kiểm chứng những gì còn chưa rõ. Làm tốt bước này giúp nhóm xác định đúng vấn đề, tránh xây một tính năng ít được sử dụng, đồng thời có cơ sở để ưu tiên và đánh giá kết quả sau khi ra mắt.

Bài học này tập trung vào cách chuyển từ lời đề nghị về giải pháp sang một mô tả nhu cầu có bằng chứng, mà không coi nhẹ hiểu biết của khách hàng hay tự suy diễn thay họ.

## 1. Tách các lớp thông tin trong một phản hồi

### 1.1. Yêu cầu tính năng là gì?

Yêu cầu tính năng mô tả một thay đổi cụ thể mà người gửi muốn sản phẩm có. Nó thường chứa tên chức năng, thành phần giao diện hoặc cách triển khai:

- “Thêm nút xuất Excel ở trang đơn hàng.”
- “Cho phép đăng nhập bằng tài khoản công ty.”
- “Gửi thông báo mỗi khi trạng thái thay đổi.”
- “Cần có ứng dụng trên điện thoại.”

Những câu này cho biết **khách hàng đang đề xuất làm gì**, nhưng có thể chưa cho biết **vì sao việc đó quan trọng trong hoàn cảnh của họ**.

Yêu cầu tính năng cũng có thể là một giải pháp hợp lý do người dùng đã thử nhiều cách khác. Vì vậy, không nên mặc định rằng khách hàng “chỉ biết đòi tính năng” hoặc rằng nhóm sản phẩm luôn biết cách tốt hơn.

### 1.2. Nhu cầu phía sau yêu cầu là gì?

Nhu cầu mô tả điều người dùng cần đạt được hoặc trở ngại họ cần vượt qua trong một bối cảnh cụ thể. Một mô tả nhu cầu hữu ích thường trả lời được:

1. Ai gặp tình huống này?
2. Tình huống nào làm nhu cầu xuất hiện?
3. Họ đang cố hoàn thành việc gì?
4. Điều gì đang cản trở và gây hậu quả gì?
5. Kết quả tốt hơn sẽ được nhận biết bằng dấu hiệu nào?

Ví dụ:

> Khi chốt số liệu cuối ngày, nhân viên vận hành cần đối chiếu các đơn đã giao với tiền thực nhận để phát hiện chênh lệch trước khi bàn giao ca, nhưng hiện phải chép mã đơn từ nhiều màn hình nên dễ bỏ sót.

Câu này mở ra nhiều lựa chọn giải quyết. Tuy nhiên, nó vẫn còn những điểm cần kiểm chứng: bước đối chiếu diễn ra thế nào, việc chép mã có thực sự là nguyên nhân chính và mức bỏ sót hiện tại là bao nhiêu.

### 1.3. Kết quả mong muốn và ràng buộc là hai lớp khác

Không nên gộp mọi thứ vào một nhãn “nhu cầu”. Tách lớp giúp nhóm biết điều gì được phép thay đổi khi tìm giải pháp.

| Lớp thông tin | Câu hỏi chính | Ví dụ |
|---|---|---|
| Bối cảnh | Việc xảy ra khi nào, ở đâu, với ai? | Nhân viên vận hành chốt đơn cuối ca |
| Công việc cần hoàn thành | Người dùng đang cố làm gì? | Đối chiếu đơn với các khoản đã nhận |
| Trở ngại hiện tại | Điều gì khiến việc đó khó? | Phải chép mã giữa nhiều màn hình |
| Hệ quả | Trở ngại gây thiệt hại gì? | Chậm bàn giao, phải gọi người ca trước để hỏi lại |
| Kết quả mong muốn | Thế nào được coi là tốt hơn? | Chỉ ra đơn chưa khớp trước khi bàn giao |
| Ràng buộc | Điều gì giải pháp phải đáp ứng? | Người nhận chỉ truy cập được mẫu bảng tính nội bộ |
| Giải pháp được đề nghị | Khách hàng muốn nhóm xây gì? | Xuất Excel theo mẫu |

Một phản hồi có thể chứa đủ hoặc chỉ một vài lớp. Phần chưa có phải được đánh dấu là chưa biết, không điền bằng phỏng đoán rồi trình bày như sự thật.

## 2. Vì sao một yêu cầu có thể dẫn tới nhiều nhu cầu?

### 2.1. Cùng tên tính năng, khác công việc

Ba người đều yêu cầu “xuất Excel”, nhưng lý do có thể khác nhau:

| Người gửi | Công việc thực tế | Tính năng xuất tệp có thể giúp gì? | Điều còn phải hỏi |
|---|---|---|---|
| Nhân viên vận hành | Tìm các đơn có số tiền chưa khớp | Đưa dữ liệu ra ngoài để so sánh | Có cần tệp hay chỉ cần danh sách ngoại lệ? |
| Trưởng bộ phận | Tổng hợp kết quả tuần | Chia sẻ số liệu trong cuộc họp | Cần dữ liệu chi tiết hay chỉ số tổng hợp? |
| Quản trị hệ thống | Chuyển dữ liệu sang công cụ khác | Cung cấp đầu vào cho quy trình nhập | Có yêu cầu định dạng, lịch chạy hay mã định danh nào? |

Nếu gộp cả ba thành một hạng mục “thêm xuất Excel”, nhóm có thể xây đúng một nút nhưng sai cột dữ liệu, sai quyền truy cập hoặc sai thời điểm sử dụng.

### 2.2. Khác tên tính năng, cùng một nhu cầu

Ngược lại, các đề nghị “thêm bộ lọc đơn lỗi”, “gửi email cuối ngày” và “xuất Excel” có thể cùng xuất phát từ nhu cầu biết đơn nào chưa được xử lý trước lúc kết thúc ca.

Ở đây, đơn vị tổng hợp có ích là **nhu cầu trong một bối cảnh**, không chỉ là tên tính năng. Nhóm vẫn giữ các đề xuất ban đầu để không mất chi tiết, nhưng không coi chúng là ba vấn đề độc lập nếu bằng chứng cho thấy cùng một nguồn gốc.

### 2.3. Không nâng mức trừu tượng quá cao

Các mô tả như “người dùng muốn tiện lợi”, “khách hàng cần tiết kiệm thời gian” hay “họ muốn tăng hiệu quả” quá rộng để hỗ trợ quyết định sản phẩm.

So sánh:

- Quá cụ thể về giải pháp: “Cần một nút xuất Excel màu xanh.”
- Quá chung về nhu cầu: “Cần làm việc hiệu quả hơn.”
- Có thể hành động: “Trước khi bàn giao ca, nhân viên cần tìm toàn bộ đơn chưa khớp tiền mà không phải kiểm tra từng đơn riêng lẻ.”

Mức mô tả tốt giữ được đối tượng, hoàn cảnh và kết quả, đồng thời chưa khóa nhóm vào một cách triển khai duy nhất.

## 3. Quy trình từ yêu cầu đến nhu cầu có bằng chứng

Có thể dùng chuỗi làm việc sau:

```mermaid
flowchart TD
    A["Lưu nguyên văn yêu cầu và nguồn"] --> B["Làm rõ vai trò, bối cảnh và lần gần nhất"]
    B --> C["Tách dữ kiện, diễn giải và điều chưa biết"]
    C --> D["Viết giả thuyết nhu cầu và xác nhận cách hiểu"]
    D --> E["Đối chiếu trường hợp khác và dữ liệu liên quan"]
    E --> F{"Có ràng buộc bắt buộc đã xác nhận?"}
    F -->|Có| G["Giữ ràng buộc khi so sánh phương án"]
    F -->|Chưa có| H["So sánh nhiều cách đạt kết quả"]
    G --> I["Kiểm chứng điều chưa chắc quan trọng nhất"]
    H --> I
    I --> J{"Đủ bằng chứng để quyết định phạm vi?"}
    J -->|Chưa| B
    J -->|Đủ| K["Quyết định, phản hồi và đo kết quả"]
```

Đây không phải một quy trình bắt buộc phải tổ chức phỏng vấn dài cho mọi yêu cầu. Một câu hỏi ngắn có thể đủ với thay đổi nhỏ, dễ đảo ngược và ít rủi ro. Với thay đổi lớn, ảnh hưởng nhiều vai trò hoặc đòi hỏi đầu tư đáng kể, cần bằng chứng sâu hơn trước khi cam kết.

### Bước 1: Giữ nguyên dấu vết phản hồi

Lưu lại lời yêu cầu gốc, thời điểm, kênh tiếp nhận, vai trò người gửi và bối cảnh họ cung cấp. Không thay câu khách hàng nói bằng cách diễn giải của nhóm.

Ví dụ:

```text
Yêu cầu gốc: “Cho tôi xuất tất cả đơn hôm nay ra Excel.”
Nguồn: trao đổi hỗ trợ với nhân viên vận hành tại một cửa hàng.
Đã biết: cần dùng cuối ca; đang chép mã đơn bằng tay.
Chưa biết: mục đích của bảng sau khi xuất; ai là người nhận bảng.
```

Nếu dữ liệu thực tế có thông tin nhạy cảm, chỉ lưu phần cần thiết cho việc nghiên cứu và tuân theo quyền truy cập, quy trình xử lý dữ liệu của tổ chức. Khi chia sẻ rộng, có thể dùng bản đã lược bỏ thông tin nhận diện.

### Bước 2: Xác định ai là người gặp vấn đề

Người yêu cầu, người trực tiếp sử dụng, người phê duyệt và người mua có thể khác nhau.

Ví dụ, chủ cửa hàng đề nghị bảng điều khiển, nhưng nhân viên là người nhập dữ liệu, kế toán là người nhận báo cáo và quản lý vùng là người sử dụng kết quả. Chỉ hỏi chủ cửa hàng có thể bỏ sót bước nhập liệu hoặc giới hạn quyền xem dữ liệu.

Cần phân biệt:

- Ai chịu trở ngại mỗi ngày?
- Ai hưởng lợi khi trở ngại được giải quyết?
- Ai phải thay đổi cách làm nếu tính năng được triển khai?
- Ai có quyền quyết định hoặc đặt ra ràng buộc?

Không suy ra nhu cầu của mọi vai trò từ lời của một người đại diện.

### Bước 3: Đi vào một tình huống đã xảy ra

Tình huống cụ thể giúp giảm câu trả lời mang tính suy đoán. Thay vì chỉ hỏi “Anh/chị có dùng tính năng này không?”, hãy tìm hiểu một lần người đó thật sự gặp vấn đề.

Các câu hỏi hữu ích:

- “Lần gần nhất anh/chị cần xuất bảng này là lúc nào?”
- “Khi đó anh/chị đang cố hoàn thành công việc gì?”
- “Anh/chị đã làm những bước nào, từ lúc bắt đầu đến lúc xong?”
- “Sau khi có bảng, ai sẽ dùng nó và dùng để làm gì?”
- “Nếu không làm được bước này thì công việc tiếp theo bị ảnh hưởng thế nào?”
- “Hiện anh/chị đang xử lý bằng cách nào? Phần nào tốn công hoặc dễ sai nhất?”
- “Có trường hợp nào anh/chị không cần bảng này không?”

Nếu phù hợp và được đồng ý, nhờ người dùng minh họa bằng dữ liệu mẫu hoặc mô tả một quy trình thật. Quan sát thao tác có thể làm lộ ra bước mà người dùng đã quen nên không nhắc đến.

### Bước 4: Tìm mức độ và phạm vi ảnh hưởng

Một vấn đề có thật chưa có nghĩa là nó xảy ra thường xuyên hay ảnh hưởng rộng. Cần tìm hiểu:

- Tần suất xảy ra trong một khoảng thời gian xác định.
- Mất bao lâu để xử lý mỗi lần.
- Số người, nhóm hoặc tài khoản bị ảnh hưởng.
- Hậu quả khi làm chậm, làm sai hoặc không làm được.
- Cách khắc phục hiện tại và chi phí của cách đó.
- Điều kiện làm vấn đề trở nên nghiêm trọng hơn.

Hỏi con số gắn với một mốc cụ thể sẽ hữu ích hơn “có thường xuyên không”. Nếu người dùng chỉ ước lượng, ghi rõ đó là ước lượng. Một vài câu chuyện phỏng vấn không tự tạo ra số liệu đại diện cho toàn bộ khách hàng.

### Bước 5: Phát biểu nhu cầu và kiểm tra cách hiểu

Một mẫu đơn giản:

> Khi **[bối cảnh]**, **[nhóm người dùng]** cần **[tiến bộ hoặc công việc cần hoàn thành]** để **[kết quả có ý nghĩa]**; hiện họ gặp **[trở ngại đã quan sát]**.

Ví dụ:

> Khi kết thúc ca, nhân viên vận hành cần xác định những đơn đã giao nhưng chưa khớp tiền để bàn giao danh sách cần xử lý; hiện họ phải ghép mã đơn và số tiền từ nhiều màn hình bằng tay.

Sau đó, kiểm tra với người gửi:

> “Tôi hiểu rằng phần quan trọng nhất là tìm đúng các đơn chưa khớp trước khi bàn giao. Xuất Excel là cách anh/chị đang hình dung để làm việc đó. Tôi hiểu như vậy đã đúng chưa, và có bước bắt buộc nào tôi đang bỏ sót không?”

Sự đồng ý của người gửi giúp xác nhận cách hiểu của một trường hợp. Nó chưa chứng minh nhu cầu phổ biến, chưa chứng minh nguyên nhân gốc và cũng chưa chứng minh giải pháp sẽ có tác dụng.

## 4. Hỏi sâu mà không dẫn dắt hoặc gây phòng thủ

### 4.1. Đổi từ bảo vệ ý tưởng sang tìm hiểu công việc

Các câu hỏi sau dễ làm người dùng thuận theo giả thuyết của nhóm:

| Câu hỏi dễ dẫn dắt | Vấn đề | Cách hỏi trung lập hơn |
|---|---|---|
| “Có phải anh/chị cần dashboard để đỡ mất thời gian không?” | Gợi cả nguyên nhân lẫn giải pháp | “Bước nào mất thời gian nhất trong lần làm gần đây?” |
| “Nếu có tính năng này anh/chị sẽ dùng hằng ngày chứ?” | Hỏi ý định tương lai, ngầm mong câu trả lời có | “Trong tuần vừa rồi việc này xuất hiện vào những lúc nào?” |
| “Tại sao không dùng bộ lọc có sẵn?” | Dễ bị hiểu là quy lỗi cho người dùng | “Anh/chị đã thử những cách nào trong sản phẩm? Chuyện gì xảy ra?” |
| “Chỉ cần báo cáo tự động là đủ đúng không?” | Đóng lựa chọn trước khi biết ràng buộc | “Đầu ra cần được dùng ở bước nào tiếp theo?” |

Người dùng có thể yêu cầu Excel vì chưa biết một chức năng hiện có. Nhưng đó chỉ là một khả năng. Có thể chức năng hiện có khó tìm, thiếu dữ liệu, không phù hợp quyền truy cập hoặc không đáp ứng quy trình ngoài sản phẩm.

### 4.2. Không hỏi “tại sao” như một cuộc chất vấn

Hỏi sâu nhiều lần có thể hữu ích, nhưng không nên máy móc lặp một câu hỏi đến khi nhận được câu trả lời mong muốn. Có thể thay bằng:

- “Điều gì khiến bước đó trở nên quan trọng?”
- “Nếu bỏ bước này thì chuyện gì xảy ra?”
- “Anh/chị có thể cho một ví dụ vừa xảy ra không?”
- “Ai cần kết quả này để tiếp tục làm việc?”

Khi người dùng chưa nhớ hoặc không có số liệu, dừng ở mức chưa biết và tìm nguồn kiểm chứng phù hợp. Không gây áp lực để họ đưa ra một con số có vẻ chính xác.

### 4.3. Nhu cầu chức năng có thể đi cùng nhu cầu cảm xúc và xã hội

Trong cùng một quy trình đối soát, người dùng có thể cần:

- **Chức năng:** tìm được các đơn chưa khớp.
- **Cảm xúc:** yên tâm rằng không bỏ sót việc trước khi kết thúc ca.
- **Xã hội hoặc phối hợp:** có bằng chứng rõ ràng khi bàn giao cho đồng nghiệp.

Không suy đoán những động cơ này từ chức danh hoặc giọng nói. Tìm dấu hiệu trong tình huống, hỏi kiểm tra và chỉ giữ chúng khi có căn cứ. Một màn hình tổng hợp nhanh có thể giải quyết phần chức năng nhưng chưa tạo được bằng chứng bàn giao mà nhóm cần.

## 5. Sản phẩm mẫu: từ yêu cầu “xuất Excel cuối ca” đến hồ sơ quyết định

Các tên, số liệu và điều kiện trong tình huống dưới đây đều là dữ liệu minh họa do bài học đặt ra, không phải kết quả nghiên cứu thị trường.

### 5.1. Phản hồi ban đầu

Một sản phẩm quản lý đơn hàng phục vụ chuỗi cửa hàng nhận được yêu cầu từ cửa hàng A:

> “Mỗi cuối ca chúng tôi phải đối soát. Cho xuất toàn bộ đơn ra Excel giúp tôi.”

Nếu chuyển thẳng thành công việc “xây xuất Excel”, nhóm chưa biết cần xuất cột nào, ai được quyền xuất và sau khi tải tệp thì công việc có thật sự hoàn tất không.

### 5.2. Đoạn trao đổi làm rõ

**Người phụ trách sản phẩm:** “Trong ca gần nhất, anh/chị đã đối soát như thế nào?”

**Nhân viên vận hành:** “Tôi mở danh sách đơn đã giao, chép mã và số tiền vào bảng. Sau đó so với danh sách các khoản đã nhận.”

**Người phụ trách sản phẩm:** “Sau khi so xong, anh/chị cần tạo ra kết quả gì?”

**Nhân viên vận hành:** “Một danh sách những đơn chưa khớp để ca sau tiếp tục kiểm tra.”

**Người phụ trách sản phẩm:** “Bảng Excel có bắt buộc phải gửi cho một bộ phận khác không?”

**Nhân viên vận hành:** “Ở cửa hàng tôi thì không, chỉ cần danh sách đó. Nhưng cửa hàng B có người nhận báo cáo theo mẫu riêng.”

**Người phụ trách sản phẩm:** “Phần nào khiến anh/chị phải làm lại trong lần gần nhất?”

**Nhân viên vận hành:** “Tôi chép thiếu mã một đơn nên phải mở lại từng màn hình.”

Đoạn trao đổi chưa chứng minh rằng đối soát tự động là giải pháp đúng. Nó làm rõ thêm mục đích của tệp và cho thấy cần kiểm tra riêng quy trình cửa hàng B, thay vì áp dụng kết luận của A cho toàn bộ chuỗi.

### 5.3. Ghi nhận thành ba nhóm

| Dữ kiện đã có trong tình huống | Diễn giải đang xem xét | Điều còn chưa biết |
|---|---|---|
| Nhân viên A chép mã đơn và số tiền bằng tay | Việc nhập lại dữ liệu có thể tạo ra lỗi | Có bao nhiêu ca bị lỗi, lỗi thuộc loại nào? |
| Đầu ra cần thiết là danh sách đơn chưa khớp | Danh sách ngoại lệ có thể hữu ích hơn tệp toàn bộ đơn | Dữ liệu trong hệ thống có đủ để xác định “chưa khớp” không? |
| A không bắt buộc gửi tệp ra ngoài | Có thể giải quyết công việc của A ngay trong sản phẩm | Nhân viên có chấp nhận thay quy trình không? |
| Theo lời nhân viên A, B có người nhận báo cáo theo mẫu riêng | Có thể tồn tại một nhu cầu liên thông khác | Mẫu nào, ai yêu cầu, có thể thay đổi hay không? |

Không đưa diễn giải ở cột giữa vào kho nhu cầu dưới dạng một sự thật đã xác nhận.

### 5.4. Viết hai nhu cầu thay vì ép thành một

**Giả thuyết nhu cầu N1:** Khi bàn giao ca, nhân viên vận hành cần tìm và chuyển tiếp những đơn chưa khớp tiền mà không phải chép lại từng mã đơn.

**Giả thuyết nhu cầu N2:** Khi gửi báo cáo cho bộ phận nhận ngoài hệ thống, người lập báo cáo cần chuyển dữ liệu theo cấu trúc mà bên nhận có thể sử dụng.

N1 tập trung vào phát hiện và bàn giao ngoại lệ. N2 tập trung vào trao đổi dữ liệu. Chúng có thể cùng được hỗ trợ bằng xuất Excel, nhưng cũng có thể cần hai cách giải khác nhau.

### 5.5. So sánh phương án theo nhu cầu

| Phương án | Phù hợp với N1 như thế nào? | Phù hợp với N2 như thế nào? | Rủi ro cần kiểm chứng |
|---|---|---|---|
| Xuất toàn bộ đơn ra tệp | Giảm chép dữ liệu nhưng vẫn phải tự tìm ngoại lệ | Có ích nếu đáp ứng được định dạng bên nhận | Người dùng vẫn ghép bảng sai; dữ liệu xuất quá rộng |
| Hiển thị danh sách đơn chưa khớp trong sản phẩm | Hỗ trợ trực tiếp việc tìm ngoại lệ | Không tự giải quyết nhu cầu gửi tệp | Quy tắc xác định ngoại lệ chưa chính xác |
| Xuất riêng danh sách ngoại lệ theo mẫu | Kết hợp giảm thao tác và tạo đầu ra bàn giao | Có ích nếu mẫu tương thích | Không đáp ứng trường hợp cần toàn bộ dữ liệu |
| Hướng dẫn dùng chức năng hiện có | Có thể giải quyết nhanh nếu tính năng đã đủ | Phụ thuộc khả năng hiện tại | Nhầm vấn đề thiếu chức năng với vấn đề khó sử dụng |
| Tích hợp hệ thống nhận dữ liệu | Có thể giảm nhiều bước thủ công | Phù hợp khi trao đổi lặp lại, yêu cầu ổn định | Chi phí duy trì, quyền truy cập và độ tin cậy |

Bảng này dùng để xác định điều cần học tiếp, chưa phải bảng xếp hạng triển khai. Cần biết độ phổ biến, tác động, mức tin cậy, chi phí và định hướng sản phẩm trước khi ưu tiên.

### 5.6. Đầu ra hoàn chỉnh: hồ sơ quyết định khám phá D1

Hồ sơ dưới đây là **quyết định mẫu cho tình huống minh họa**, không phải kết quả thử nghiệm đã diễn ra. Nó đi từ phản hồi gốc đến phạm vi học tiếp có thể bàn giao cho nhóm thiết kế và nghiên cứu.

| Trường | Nội dung bàn giao |
|---|---|
| Đầu vào có dấu vết | R-A: lời yêu cầu xuất toàn bộ đơn của A; E-A1: nhân viên kể việc chép thiếu mã; E-A2: A không bắt buộc gửi tệp; E-B1: thông tin về mẫu của B mới được A thuật lại |
| Nhu cầu đang xét | N1: tìm và bàn giao đơn chưa khớp không cần chép mã; N2: chuyển dữ liệu theo cấu trúc bên nhận sử dụng được |
| Mức tin cậy | N1 được làm rõ ở một trường hợp A, chưa rõ mức phổ biến; N2 chưa xác minh trực tiếp với người nhận ở B; nguyên nhân và hiệu quả giải pháp vẫn là giả thuyết |
| Quyết định trong bài mẫu | Chỉ chuẩn bị nguyên mẫu danh sách ngoại lệ cho N1 với dữ liệu giả; chưa cam kết xây xuất toàn bộ đơn và chưa mở rộng sang B |
| Lý do chọn phép thử | Nguyên mẫu tập trung kiểm tra khả năng tìm đúng ngoại lệ và bàn giao; không phải đầu tư ngay vào định dạng xuất khi chưa biết tệp có bắt buộc ở A không |
| Việc phải làm trước khi thử | Người vận hành và người nhận bàn giao thống nhất quy tắc đối soát, bộ đáp án kiểm tra và quyền xem dữ liệu; người phụ trách sản phẩm xác minh riêng mẫu và thẩm quyền đặt ràng buộc ở B |
| Nhiệm vụ thử | Người có vai trò vận hành tìm và bàn giao danh sách cần kiểm tra trong bộ dữ liệu giả, không chép lại mã; người quan sát ghi cách hoàn tất và các bước cần trợ giúp |
| Đo kết quả | Ghi thời gian từ lúc nhận nhiệm vụ đến khi người nhận xác nhận đúng danh sách; đối chiếu số đơn bị bỏ sót/gắn nhầm với bộ đáp án; ghi có/không phải chép mã |
| Cổng quyết định sau thử | Nếu sai danh sách hoặc lộ dữ liệu ngoài quyền: dừng và sửa giả thuyết/quy tắc; nếu đạt bộ tiêu chí mẫu: chỉ đủ cơ sở thử ở quy trình khác và ước lượng đầu tư, chưa đủ để tuyên bố hiệu quả trên toàn chuỗi |
| Đóng vòng phản hồi | Báo rõ D1 mới là quyết định chuẩn bị nguyên mẫu cho N1, N2 còn cần xác minh; chưa có kết quả thử hoặc ngày phát hành. Khi có quyết định mới, cập nhật hồ sơ và trả lời người gửi theo đúng phạm vi đã chốt |

Để phép thử tự kiểm tra được, bổ sung **bộ dữ liệu giả chỉ dùng cho D1**. Đơn vị tiền là đồng; “đã nhận” ở đây là khoản đã được xác nhận cho đúng ca, không phải mọi khoản có thể xuất hiện sau này.

| Mã đơn | Cửa hàng | Tiền phải khớp | Tiền đã nhận được xác nhận | Kết quả kỳ vọng của bộ mẫu |
|---|---|---:|---:|---|
| A101 | A | 100.000 | 100.000 | Đã khớp, không nằm trong danh sách chênh lệch |
| A102 | A | 150.000 | 120.000 | Cần kiểm tra chênh lệch 30.000 |
| A103 | A | 80.000 | Chưa có dữ liệu | Chưa đủ dữ liệu để kết luận, tách khỏi nhóm đã xác định chênh lệch |
| B201 | B | 200.000 | 180.000 | Không được hiển thị cho người chỉ có quyền A |

Quy tắc mẫu do bài học đặt ra: chỉ so sánh tiền khi dữ liệu đã đủ và cùng phạm vi ca; “chưa có dữ liệu” không được tự đổi thành số 0. Đây là quy tắc cho phép thử, cần được chuyên gia vận hành xác nhận trước khi áp dụng trong sản phẩm thật.

**Tiêu chí chấp nhận của nguyên mẫu D1 (Given–When–Then):**

| Mã | Given — Điều kiện | When — Thao tác | Then — Kết quả bắt buộc |
|---|---|---|---|
| AC1 | Người thử chỉ có quyền xem A và dùng bộ dữ liệu giả như bảng | Mở danh sách bàn giao của A | A102 nằm ở nhóm chênh lệch với số tiền 30.000; A101 không bị gắn nhầm; không hiển thị B201 |
| AC2 | A103 chưa có khoản nhận được xác nhận | Người thử xem A103 | Ghi “chưa đủ dữ liệu”, không khẳng định thiếu 80.000 và không kết luận ca đã khớp hoàn toàn |
| AC3 | Người nhận bàn giao trong phép thử có quyền với A | Người vận hành bàn giao kết quả | Người nhận truy cập được A102 và A103 kèm trạng thái tương ứng mà không ai phải chép mã; đối chiếu đầu ra với bộ đáp án |
| AC4 | Có yêu cầu lấy dữ liệu B nhưng quyền của người thử chỉ có A | Thử chuyển phạm vi sang B | Từ chối truy cập; không dùng xuất tệp để vượt quyền |
| AC5 | Người nhận ở B xác nhận mẫu tệp là bắt buộc và cung cấp mẫu được phép dùng | Nhóm đánh giá áp dụng D1 cho B | Tách nhánh N2 và kiểm tra tương thích mẫu; không coi việc A dùng được danh sách là bằng chứng B đã được đáp ứng |

Thông điệp mẫu sau khi quyết định D1 được chốt: “Cảm ơn anh/chị đã làm rõ quy trình. Nhóm đã chọn chuẩn bị nguyên mẫu dùng dữ liệu giả để kiểm tra việc tìm và bàn giao đơn chưa khớp; đây chưa phải cam kết phát triển tính năng. Yêu cầu mẫu báo cáo của B còn cần xác minh riêng, hiện chưa có lịch phát hành được xác nhận.”

### 5.7. Vì sao chọn thiết kế này và xử lý ngoại lệ thế nào?

1. **Liên kết R-A → E-A → N1/N2 → D1:** Giữ được nguồn gốc và mức tin cậy, nên người đọc không nhầm lời A thuật lại về B thành điều B đã xác nhận.
2. **Thử một nhu cầu trước khi chọn tính năng chung:** N1 và N2 có công việc khác nhau. Tách nhánh giúp nhóm không tối ưu danh sách trong sản phẩm rồi bỏ quên đầu ra bắt buộc ngoài hệ thống.
3. **Đo độ đúng trước tốc độ:** Danh sách nhanh nhưng bỏ sót đơn vẫn không hoàn thành nhu cầu bàn giao. Bộ đáp án, số gắn nhầm/bỏ sót và quyền truy cập tạo điều kiện dừng cụ thể.
4. **Giữ trạng thái “chưa đủ dữ liệu”:** A103 không phải đơn đã khớp cũng chưa phải đơn được xác nhận thiếu tiền. Tách trạng thái này tránh tạo kết luận chắc chắn từ đầu vào thiếu.

Ngoại lệ chính là trường hợp B xác nhận có ràng buộc định dạng: kiểm tra với người có thẩm quyền rồi thử đầu ra theo mẫu, không ép dùng danh sách của A. Nếu dữ liệu chưa đồng bộ hoặc người nhận thiếu quyền, không đánh dấu bàn giao hoàn tất; hiển thị giới hạn và xử lý quyền theo quy trình, không tải toàn bộ dữ liệu ra ngoài để né kiểm soát. Trong phạm vi bài mẫu, chưa có kết quả sử dụng thật nên không được báo “giảm thời gian đối soát” hay đưa D1 thẳng vào lộ trình đã cam kết.

## 6. Viết hồ sơ nhu cầu để nhóm khác sử dụng được

Một tiêu đề “Khách cần Excel” dễ hiểu nhanh nhưng không đủ để thiết kế, ưu tiên hoặc đo lường. Một hồ sơ ngắn có thể dùng cấu trúc sau:

```text
Mã nhu cầu: N1
Người dùng và bối cảnh:
  Nhân viên vận hành bàn giao công việc cuối ca.

Yêu cầu gốc:
  “Mỗi cuối ca chúng tôi phải đối soát. Cho xuất toàn bộ đơn ra Excel giúp tôi.”

Công việc / kết quả mong muốn:
  Xác định và bàn giao các đơn chưa khớp tiền.

Trở ngại quan sát được:
  Phải chép mã đơn, số tiền từ nhiều màn hình vào bảng đối chiếu.

Bằng chứng:
  Ghi nhận một trường hợp cụ thể tại cửa hàng A trong tình huống minh họa.
  Chưa có số liệu đại diện cho các cửa hàng khác.

Giả thuyết cần kiểm chứng:
  Nhập lại dữ liệu là một nguồn gây bỏ sót đáng kể.
  Dữ liệu hiện có đủ để tạo danh sách ngoại lệ chính xác.

Ràng buộc:
  Chỉ người có quyền phù hợp được xem dữ liệu ca / cửa hàng liên quan.
  Cần làm rõ yêu cầu định dạng của bên nhận tại cửa hàng B.

Dấu hiệu giải quyết được nhu cầu:
  Người dùng hoàn tất bàn giao với danh sách ngoại lệ đúng,
  không cần chép lại mã đơn bằng tay.

Phương án đang xem xét:
  Danh sách trong sản phẩm; xuất ngoại lệ; xuất toàn bộ dữ liệu.

Bước tiếp theo:
  Quan sát thêm ca đối soát thuộc các quy trình khác nhau;
  kiểm tra quy tắc và độ đầy đủ của dữ liệu.
```

Không nhất thiết tạo một tài liệu dài cho từng phản hồi. Có thể lưu trong công cụ tiếp nhận phản hồi đang dùng, miễn giữ được liên kết từ nhu cầu tới bằng chứng và tới các phương án đã cân nhắc.

Hai nguyên tắc quan trọng:

- **Giữ riêng nhu cầu và giải pháp:** Một nhu cầu có thể được liên kết với nhiều phương án. Một phương án cũng có thể phục vụ nhiều nhu cầu.
- **Cập nhật mức tin cậy theo bằng chứng:** Nhiều người lặp lại một ý kiến vẫn chưa đủ nếu họ đang thuật lại cùng một sự cố hoặc cùng nguồn thông tin.

## 7. Kiểm chứng nhu cầu trước khi cam kết giải pháp

Cần tách ba câu hỏi vì mỗi câu hỏi cần loại bằng chứng khác nhau.

### 7.1. Vấn đề có thật và đáng giải quyết không?

Có thể dùng:

- Phỏng vấn về tình huống đã xảy ra, đặc biệt khi có thể xem quy trình hoặc đầu ra mẫu.
- Quan sát công việc hiện tại để nhận biết thao tác lặp lại, điểm chờ và cách xử lý vòng ngoài.
- Dữ liệu hỗ trợ, nếu có, về lỗi, thời gian xử lý hoặc số lần cần trợ giúp.
- Phản hồi của những vai trò liên quan, kể cả người không đề nghị tính năng đó.

Dữ liệu hành vi cho biết một phần điều đã diễn ra, nhưng thường không tự giải thích lý do. Ngược lại, lời kể giúp hiểu bối cảnh nhưng có thể thiếu chính xác về tần suất hoặc thời lượng. Kết hợp các nguồn giúp giảm khoảng trống; không biến sự trùng hợp thành kết luận nhân quả.

### 7.2. Phạm vi nhu cầu rộng đến đâu?

Khi tổng hợp phản hồi:

- Tách số lượt phản hồi, số người và số tài khoản hoặc tổ chức duy nhất.
- Nêu rõ khoảng thời gian thu thập và nhóm khách hàng được quan sát.
- Không tính năm phiếu hỗ trợ từ cùng một tài khoản là năm khách hàng độc lập.
- Phân nhóm theo quy trình, vai trò và điều kiện sử dụng có liên quan.
- Tìm trường hợp trái chiều: ai không gặp vấn đề, và họ khác ở điểm nào?

Ví dụ, 12 lượt nhắc tới Excel từ ba cửa hàng cho biết có tín hiệu lặp lại trong ba cửa hàng đó. Nó không cho phép kết luận “12 khách hàng cần Excel”, càng không cho biết tỷ lệ trong toàn bộ thị trường nếu chưa biết mẫu và cách chọn mẫu.

Một nhóm nhỏ vẫn có thể rất quan trọng nếu vấn đề chặn công việc cốt lõi hoặc liên quan trực tiếp đến phân khúc mục tiêu. Số đông không phải tiêu chí duy nhất.

### 7.3. Giải pháp có giúp hoàn thành công việc không?

Sau khi hiểu nhu cầu đủ rõ, chọn cách thử phù hợp với điểm chưa chắc:

| Điều chưa chắc nhất | Cách kiểm chứng có thể dùng | Cần quan sát |
|---|---|---|
| Người dùng có thực sự cần tệp? | Cho thử hai luồng mẫu: danh sách trong sản phẩm và xuất tệp | Họ hoàn tất công việc bằng luồng nào; còn bước ngoài nào? |
| Quy tắc nhận diện ngoại lệ có đúng? | Đối chiếu đầu ra mẫu với bộ tình huống do người có chuyên môn kiểm tra | Ngoại lệ bị bỏ sót, trường hợp bị gắn nhầm |
| Mẫu xuất có dùng được ở bước tiếp theo? | Thử mẫu với dữ liệu giả hoặc dữ liệu được phép sử dụng | Bên nhận có thể đọc / nhập mà không sửa thủ công không? |
| Hướng dẫn hiện có có đủ? | Quan sát người dùng thực hiện nhiệm vụ sau khi được chỉ dẫn | Có tự làm lại được, có cần trợ giúp lặp lại không? |

Đặt người dùng vào một nhiệm vụ cụ thể, không chỉ cho xem giao diện rồi hỏi “có thích không”. Sự yêu thích hoặc đồng ý với ý tưởng khác với bằng chứng hoàn tất công việc.

Các thử nghiệm thủ công hoặc nguyên mẫu phải được giới hạn phạm vi và quyền truy cập. Không vì muốn học nhanh mà tạo thêm tệp chứa dữ liệu khách hàng hoặc chia sẻ cho người không có quyền.

## 8. Đo kết quả ở cấp nhu cầu, không chỉ ở cấp tính năng

Nếu mục tiêu chỉ là “ra mắt xuất Excel”, nhóm có thể hoàn thành kế hoạch dù người dùng vẫn mất nhiều thời gian để đối soát. Để đánh giá giá trị, cần đo cả việc sử dụng và kết quả công việc.

Ví dụ về các chỉ số có thể cân nhắc cho N1:

- Thời gian từ lúc bắt đầu đối soát đến lúc có danh sách bàn giao được xác nhận.
- Tỷ lệ ca hoàn thành bàn giao mà không phải chép lại mã đơn.
- Số trường hợp bỏ sót ngoại lệ trong phạm vi được kiểm tra độc lập.
- Số lần phải nhờ hỗ trợ để hoàn tất đối soát.
- Tỷ lệ người dùng thực sự hoàn tất luồng sau khi bắt đầu, trong nhóm đủ điều kiện sử dụng.

Cần định nghĩa rõ từng chỉ số trước khi đo. Chẳng hạn, “thời gian đối soát” có bao gồm lúc chờ hệ thống khác trả dữ liệu không? “Hoàn thành” là bấm nút hay đầu ra đã được người nhận chấp nhận? “Không bỏ sót” được xác minh bằng nguồn nào?

Nếu có điều kiện, lấy đường cơ sở trước khi thay đổi, xác định nhóm được quan sát và so sánh trong bối cảnh tương đồng. Không tự gán mọi cải thiện sau phát hành cho tính năng mới nếu đồng thời có thay đổi nhân sự, quy trình hoặc lượng đơn.

Số lượt xuất tệp là tín hiệu sử dụng. Nó có thể tăng vì nhiều người thấy hữu ích, nhưng cũng có thể tăng vì họ phải tải đi tải lại khi bộ lọc sai hoặc dữ liệu thiếu. Cần đọc chỉ số cùng kết quả công việc.

Với giải pháp nhận diện ngoại lệ, cũng cần chỉ số bảo vệ: tỷ lệ gắn nhầm, bỏ sót, thời gian xử lý hệ thống và việc lộ dữ liệu ngoài phạm vi cho phép. Rút ngắn thời gian nhưng làm người dùng bỏ sót đơn không phải là kết quả tốt.

## 9. Những trường hợp cần thận trọng khi “đào sâu nhu cầu”

### 9.1. Yêu cầu chứa ràng buộc không thể tùy tiện thay thế

Nếu bên nhận chỉ chấp nhận một cấu trúc tệp cụ thể, việc nhóm tìm được màn hình đẹp hơn không tự loại bỏ yêu cầu xuất tệp. Cần xác minh ai đặt ràng buộc, ràng buộc có hiệu lực trong phạm vi nào và có thể thay đổi hay không.

Tương tự, các yêu cầu về khả năng tiếp cận, trao đổi dữ liệu hoặc một nghĩa vụ đã được tổ chức xác nhận có thể đặt ra điều kiện chấp nhận bắt buộc. Người làm sản phẩm cần làm rõ và phối hợp người có thẩm quyền, không dùng câu “đó chỉ là giải pháp” để bỏ qua.

### 9.2. Người dùng báo lỗi hoặc sự cố đang chặn công việc

Không bắt người dùng chứng minh lại nhu cầu cơ bản khi một chức năng đã cam kết bị hỏng. Trước hết cần tiếp nhận triệu chứng, mức ảnh hưởng và xử lý theo quy trình sự cố phù hợp. Việc tìm nhu cầu sâu hơn có thể diễn ra sau hoặc song song, miễn không trì hoãn khắc phục cần thiết.

### 9.3. Khách hàng đã có chuyên môn sâu

Một khách hàng có thể biết chính xác định dạng tích hợp hoặc bước vận hành họ cần. Hãy hỏi để hiểu căn cứ và điều kiện, thay vì cố thay tên yêu cầu của họ bằng một nhu cầu chung chung.

Câu hỏi hữu ích là: “Có điều kiện kỹ thuật hoặc quy trình nào khiến phương án này là bắt buộc không?” Sau khi xác minh, giải pháp được đề nghị có thể trở thành một ràng buộc hợp lệ hoặc phương án ưu tiên.

### 9.4. Yêu cầu đến từ bán hàng hoặc khách hàng lớn

Giá trị thương mại của yêu cầu đáng được cân nhắc, nhưng không thay thế bằng chứng về người sử dụng. Cần tách:

- Điều đã được khách hàng xác nhận.
- Điều người trung gian diễn giải.
- Điều đã có cam kết được phép thực hiện.
- Điều vẫn đang thương lượng hoặc mới là đề xuất.

Không ghi “điều kiện bắt buộc để ký hợp đồng” nếu mới chỉ nghe một giả định nội bộ. Nếu có cam kết hiện hữu, đưa đúng phạm vi cam kết vào quá trình ra quyết định thay vì xử lý như một phiếu phản hồi thông thường.

## 10. Từ nhu cầu tới ưu tiên và phản hồi cho khách hàng

Một nhu cầu được xác nhận chưa tự động trở thành hạng mục trên lộ trình. Sau bước khám phá, nhóm vẫn cần xem xét:

- Mức độ nghiêm trọng và phạm vi ảnh hưởng.
- Mức tin cậy của bằng chứng.
- Mức phù hợp với người dùng mục tiêu và định vị sản phẩm.
- Giá trị dự kiến so với chi phí, rủi ro và việc phải hoãn các công việc khác.
- Khả năng giải quyết bằng cải thiện quy trình, hướng dẫn hoặc chức năng sẵn có.
- Các ràng buộc và cam kết đã được xác nhận.

Một trạng thái theo dõi có thể là “đã làm rõ nhu cầu, đang kiểm chứng phạm vi”, “đang thử phương án”, “chưa ưu tiên” hoặc “đã quyết định không triển khai trong phạm vi hiện tại”. Cần định nghĩa trạng thái để người gửi không nhầm “đã ghi nhận” với “đã cam kết phát triển”.

Khi phản hồi, có thể dùng cấu trúc:

1. Xác nhận cách hiểu về công việc và trở ngại.
2. Nói rõ điều đã biết và điều đang cần kiểm tra.
3. Nêu bước tiếp theo trong phạm vi thực sự đã được quyết định.
4. Nếu có cách xử lý hiện tại đã được kiểm tra, chỉ dẫn ngắn gọn.
5. Không hứa ngày phát hành khi chưa có căn cứ.

Ví dụ khi chưa chốt phương án:

> “Cảm ơn anh/chị đã mô tả quy trình cuối ca. Nhóm hiểu rằng anh/chị cần tìm đúng các đơn chưa khớp để bàn giao, và bước chép mã hiện tại dễ bỏ sót. Chúng tôi đang kiểm tra thêm yêu cầu định dạng của bộ phận nhận báo cáo trước khi chọn cách hỗ trợ. Hiện chưa có lịch phát hành được xác nhận.”

Ví dụ này minh họa cách thông báo trạng thái, không phải mẫu để luôn hứa nhóm đang nghiên cứu. Chỉ nói nhóm đang làm một việc khi việc đó thực sự đang diễn ra.

Sau khi triển khai hoặc kết thúc đánh giá, đóng vòng phản hồi bằng kết quả phù hợp: giải pháp nào đã có, nó phục vụ phần nhu cầu nào, giới hạn còn lại là gì và cách người dùng tiếp cận. Nếu quyết định không làm, nói rõ trong phạm vi có thể chia sẻ; không để trạng thái chờ vô thời hạn chỉ để tránh một câu trả lời khó.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chép “thêm xuất Excel” thẳng vào lộ trình | Chọn giải pháp trước khi biết công việc; dễ xây xong mà vẫn phải chép tay | Giữ yêu cầu gốc, liên kết hồ sơ có vai trò, bối cảnh, kết quả và bằng chứng; chỉ xét cam kết sau khi so sánh phương án |
| Đổi tên thành “nhu cầu có nút xuất” | Vẫn khóa vào một giải pháp nên không mở được lựa chọn | Sai: “cần nút xuất”; đúng: “cần bàn giao đúng đơn chưa khớp cuối ca”; thử nêu thêm một cách đáp ứng không cần nút xuất |
| Kết luận “chép tay là nguyên nhân chính” từ một lời phàn nàn | Nhầm diễn giải với dữ kiện, có thể sửa sai nút thắt | Tách “người dùng kể chép thiếu mã” khỏi giả thuyết nguyên nhân; quan sát ca cụ thể và đối chiếu dữ liệu thiếu trước khi kết luận |
| Gộp mọi phản hồi có từ “Excel” thành một nhóm | Cùng tên tính năng che mất các quy trình đối soát, báo cáo và nhập liệu khác nhau | Nhóm theo công việc, vai trò, bối cảnh; giữ liên kết tới cùng phương án xuất tệp nếu có, nhưng tách N1 khỏi N2 |
| Ghi “12 khách hàng” khi có 12 lượt nhắc từ ba cửa hàng | Đếm trùng làm phóng đại độ phổ biến | Ghi riêng lượt phản hồi, người và tài khoản/cửa hàng trong kỳ; ví dụ chỉ kết luận 12 lượt, ba cửa hàng, chưa biết tỷ lệ thị trường |
| Gạt đề xuất đăng nhập công ty vì cho rằng khách chỉ nói giải pháp | Bỏ qua chuyên môn hoặc ràng buộc bắt buộc, làm mất niềm tin | Hỏi ai đặt điều kiện và xin mô tả được phép chia sẻ; nếu đã xác nhận bắt buộc, giữ nó trong tiêu chí chấp nhận và thử phương án khách đề nghị |
| Chỉ hỏi “có thích không?” rồi coi là xác nhận giá trị | Sự đồng tình không chứng minh người dùng hoàn tất công việc | Giao nhiệm vụ cụ thể và kiểm tra đầu ra được người nhận chấp nhận; ghi bước cần trợ giúp, không chỉ điểm yêu thích |
| Chỉ báo cáo số lượt tải tệp tăng | Tải lại vì thiếu dữ liệu cũng làm chỉ số tăng dù nhu cầu chưa được đáp ứng | Ghép lượt tải với thời gian hoàn tất, độ đúng của danh sách và số lần chép mã; dừng nếu nhanh hơn nhưng bỏ sót ngoại lệ |
| Hứa “sẽ có trong bản tới” để kết thúc trao đổi | Biến ghi nhận thành cam kết vượt quyết định và nguồn lực | Dùng đúng trạng thái “đã ghi nhận”, “đang kiểm chứng” hoặc “chưa ưu tiên”; nêu bước đã được chốt, không tự thêm ngày phát hành |

## Bài thực hành

Bốn bài dưới đây độc lập, không cộng dữ kiện với nhau hoặc với ca đối soát. Dữ liệu đều là minh họa; nơi chưa có bằng chứng phải ghi “chưa biết” hoặc “giả thuyết”. Các bài tăng từ tách lớp thông tin đến thiết kế quyết định tổng hợp.

### Bài 1. Tách yêu cầu thông báo khỏi công việc cần làm

**Đầu vào:** Một quản lý cửa hàng nói: “Hãy gửi thông báo cho tôi mỗi khi nhân viên sửa đơn hàng.” Chưa có ví dụ sự cố hoặc dữ liệu tần suất.

**Đầu ra:** (a) Chép đúng yêu cầu gốc; (b) viết hai giả thuyết nhu cầu khác nhau; (c) viết ba câu hỏi trung lập phân biệt chúng; (d) nêu một ràng buộc cần xác minh; (e) chỉ ra bằng chứng có thể đổi quyết định giữa thông báo tức thời và lịch sử thay đổi; (f) viết một câu phản hồi chưa cam kết tính năng.

### Bài 2. Kiểm chứng trước khi sao chép lịch kéo thả

**Đầu vào:** Một người dùng phần mềm lập kế hoạch nói: “Tôi muốn có lịch kéo thả giống công cụ cũ.” Chưa biết họ cần đổi lịch nhanh, phát hiện chồng chéo hay giảm công học giao diện mới.

**Đầu ra:** (a) Chép yêu cầu gốc; (b) viết hai giả thuyết nhu cầu cạnh tranh; (c) soạn ba câu hỏi trung lập để phân biệt chúng; (d) nêu một ràng buộc cần xác minh; (e) thiết kế phép thử so sánh hai phương án bằng nhiệm vụ cụ thể và kết quả quan sát được, không hỏi mức yêu thích; (f) viết một câu phản hồi chưa cam kết tính năng.

### Bài 3. Xử lý điều kiện đăng nhập của doanh nghiệp

**Đầu vào:** Một quản trị viên nói: “Sản phẩm phải có đăng nhập bằng tài khoản công ty thì chúng tôi mới tiếp tục đánh giá.” Chưa có xác nhận từ bên đặt điều kiện, chưa có cam kết hợp đồng được cung cấp.

**Đầu ra:** (a) Chép yêu cầu gốc; (b) viết hai giả thuyết nhu cầu; (c) soạn ba câu hỏi trung lập; (d) nêu ràng buộc cần xác minh và nguồn có thẩm quyền; (e) nêu bằng chứng có thể đổi quyết định cùng hai nhánh xử lý khi điều kiện được xác nhận bắt buộc hoặc mới là sở thích; (f) viết phản hồi chưa cam kết tính năng. Không tự bịa tên công nghệ hoặc khẳng định có nghĩa vụ hợp đồng.

### Bài 4. Tổng hợp phản hồi thành quyết định kiểm chứng

**Đầu vào:** Trong một tuần, sản phẩm quản lý công việc nhận các phiếu dưới đây. Mỗi người chỉ thuộc một tổ chức; các phiếu trong từng hàng cùng mô tả một công việc. Đây là mẫu hỗ trợ tự chọn, không có tổng số khách hàng hoặc tổng số người dùng.

| Nhóm phiếu | Tổ chức | Số người duy nhất | Số phiếu | Nội dung đã được ghi nhận |
|---|---|---:|---:|---|
| R1 | X | 2 | 4 | Đề nghị xuất Excel để tổng hợp báo cáo tuần cho quản lý; chưa rõ đầu ra cần những cột nào |
| R2 | Y | 1 | 3 | Đề nghị xuất Excel để nhập vào công cụ kế toán; người gửi nói có mẫu cố định nhưng chưa cung cấp mẫu hoặc người xác nhận |
| R3 | Z | 1 | 2 | Đề nghị bộ lọc việc quá hạn để phân công lại đầu ngày; chưa biết có cần tệp không |

**Đầu ra:** (a) Tính số phiếu, người, tổ chức và nêu giới hạn suy rộng; (b) viết ba giả thuyết nhu cầu, liên kết với R1–R3; (c) chọn một điều chưa chắc và cách kiểm chứng cho mỗi nhóm; (d) viết quy tắc xử lý khi mẫu của Y được xác nhận bắt buộc; (e) chọn một phép thử đầu tiên, kèm kết quả thành công và chỉ số bảo vệ; (f) viết phản hồi trạng thái cho Y, giả sử nhóm mới hoàn tất bước ghi nhận, chưa quyết định nghiên cứu hay xây tính năng.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1.**

- (a) Yêu cầu gốc: “Hãy gửi thông báo cho tôi mỗi khi nhân viên sửa đơn hàng.” Không thêm lý do chưa được cung cấp.
- (b) H1: quản lý cần phát hiện thay đổi có rủi ro để can thiệp ngay. H2: quản lý cần dấu vết để giải thích chênh lệch cuối ngày. Cả hai mới là giả thuyết vì câu gốc không nói thời điểm hoặc hành động tiếp theo.
- (c) “Lần sửa đơn gần nhất khiến anh/chị phải xử lý là lần nào?”; “Sau khi biết thay đổi đó, anh/chị đã làm gì và cần làm vào lúc nào?”; “Loại sửa đổi nào cần chú ý, loại nào không cần hành động?”. Các câu này tìm tình huống và thời điểm cần kết quả, không gợi sẵn thông báo.
- (d) Cần xác minh quyền quản lý được xem thông tin nào; gửi mọi chi tiết cho mọi quản lý có thể vượt quyền. Cũng cần kiểm tra nguy cơ quá tải thông báo khi thiết kế phép thử.
- (e) Quan sát một quy trình xử lý thực tế: nếu chờ tới cuối ngày làm mất cơ hội can thiệp, H1 mạnh hơn; nếu chỉ cần truy lại người sửa để đối chiếu, lịch sử có thể phù hợp. Bằng chứng về thời điểm hành động giúp chọn phương án, không phải số lượt nói thích chuông báo.
- (f) “Cảm ơn anh/chị, nhóm đã ghi nhận yêu cầu thông báo; để xác định đúng phạm vi, còn cần làm rõ thay đổi nào cần xử lý và vào thời điểm nào, hiện chưa có cam kết triển khai.” Câu này phân biệt ghi nhận với quyết định xây.

**Bài 2.**

- (a) Yêu cầu gốc: “Tôi muốn có lịch kéo thả giống công cụ cũ.”
- (b) H1: người dùng cần điều chỉnh kế hoạch nhanh khi thứ tự thay đổi. H2: người dùng cần nhận ra các phần việc chồng chéo. Chi phí học lại cũng có thể là trở ngại, nhưng chưa được coi là sự thật khi chưa có ví dụ.
- (c) “Trong lần gần nhất phải đổi kế hoạch, anh/chị đã làm những bước nào?”; “Anh/chị nhận biết hai việc bị trùng lịch bằng cách nào?”; “Điểm nào trong luồng hiện tại khiến lần đó khó hoàn tất?”. Chúng phân biệt trở ngại chỉnh sửa với trở ngại quan sát.
- (d) Xác minh việc thao tác bằng bàn phím/công cụ hỗ trợ có cần được đáp ứng không; không chọn kéo thả làm cách duy nhất nếu loại trừ người cần cách nhập khác.
- (e) Với H1, giao nhiệm vụ dời ba công việc để xử lý một thay đổi kế hoạch trên dữ liệu giả; so sánh nguyên mẫu kéo thả với cách sửa thời gian trực tiếp. Quan sát hoàn tất đúng lịch, số lần sửa nhầm, trợ giúp và thời gian. Không dùng một phép thử này để tuyên bố đã chứng minh H2; muốn kiểm tra H2 cần nhiệm vụ nhận biết xung đột.
- (f) “Cảm ơn anh/chị, yêu cầu lịch kéo thả đã được ghi nhận; nhóm chưa chốt phương án và cần phân biệt trở ngại đổi lịch với trở ngại nhận biết chồng chéo.” Không mặc định quen công cụ cũ là lý do đủ để sao chép giao diện, cũng không bỏ qua chi phí học nếu có bằng chứng.

**Bài 3.**

- (a) Yêu cầu gốc: “Sản phẩm phải có đăng nhập bằng tài khoản công ty thì chúng tôi mới tiếp tục đánh giá.”
- (b) H1: quản trị viên cần giảm công tạo và quản lý nhiều tài khoản. H2: tổ chức cần kiểm soát cấp/thu hồi quyền theo quy trình nội bộ. Từ “phải” là tín hiệu cần xác minh, chưa chứng minh nghĩa vụ hợp đồng.
- (c) “Ai đặt điều kiện cho vòng đánh giá này?”; “Lần cấp hoặc thu hồi quyền gần nhất được thực hiện thế nào?”; “Điều kiện cụ thể nào phải được đáp ứng để được tiếp tục đánh giá?”. Các câu hỏi truy nguồn và công việc, không áp sẵn một công nghệ.
- (d) Xác minh quy tắc kiểm soát truy cập với vai trò có thẩm quyền bằng tài liệu hoặc tiêu chí được phép chia sẻ; không yêu cầu gửi mật khẩu hoặc cấu hình nhạy cảm.
- (e) Bằng chứng có thể đổi quyết định là bộ tiêu chí đánh giá được phê duyệt và mô tả quy trình tài khoản hiện tại. Nếu có ràng buộc bắt buộc: giữ nó trong phạm vi phương án và đánh giá khả năng đáp ứng trước khi hứa. Nếu chỉ là sở thích: so sánh các cách giảm công hoặc kiểm soát quyền bằng nhiệm vụ thật, không tự loại đề xuất ban đầu. Dù nhánh nào cũng chưa tự động có ưu tiên đầu tư.
- (f) “Cảm ơn anh/chị, nhóm ghi nhận đây là điều kiện được nêu cho vòng đánh giá; phạm vi yêu cầu và khả năng đáp ứng vẫn cần được xác nhận, hiện chưa có cam kết triển khai.”

**Bài 4.**

- (a) Có 9 phiếu, 4 người và 3 tổ chức trong tuần. Không gọi đó là 9 khách hàng, không tính tỷ lệ toàn bộ thị trường khi thiếu mẫu số và mẫu không đại diện.
- (b) N-R1: người tổng hợp cần tạo đầu ra tuần mà quản lý sử dụng được; N-R2: người gửi dữ liệu cần đưa dữ liệu sang công cụ kế toán theo cấu trúc nhận; N-R3: người điều phối cần xác định việc quá hạn để phân công lại đầu ngày. Cả ba là giả thuyết cần kiểm chứng; giữ liên kết R1, R2, R3, không gộp R1 và R2 chỉ vì đều nhắc Excel.
- (c) R1: chưa biết đầu ra và bước tổng hợp; xem một báo cáo tuần đã lược dữ liệu nhạy cảm và quan sát cách làm. R2: chưa xác minh mẫu bắt buộc; làm rõ với người nhận được phép tham gia và thử nhập dữ liệu giả. R3: chưa biết điểm khó ở tìm việc hay phân công; quan sát một buổi điều phối với ví dụ đã xảy ra. Mỗi phép kiểm tra nhắm một khoảng trống cụ thể.
- (d) Nếu người có thẩm quyền xác nhận mẫu Y là bắt buộc: giữ định dạng/cột/trường bắt buộc được cung cấp làm điều kiện chấp nhận và thử tương thích; không thay bằng một màn hình dù màn hình đó thuận tiện. Chưa có mẫu thì đánh dấu chưa đủ dữ kiện, không đoán cấu trúc.
- (e) Một lựa chọn hợp lý là kiểm tra N-R3 bằng nguyên mẫu bộ lọc trên bộ dữ liệu giả đã có đáp án: giao nhiệm vụ tìm và phân công lại việc quá hạn. Thành công trong phép thử khi tìm đúng toàn bộ tập việc theo quy tắc đã thống nhất và hoàn tất phân công mà không chép mã. Bảo vệ: không gắn nhầm việc chưa quá hạn, không sửa hoặc hiện việc ngoài quyền. Chọn R3 ở đây vì có thể thu hẹp câu hỏi để học, không phải vì đã chứng minh nó có giá trị lớn nhất; vẫn cần chi phí, tác động và chiến lược để ưu tiên thật.
- (f) “Cảm ơn anh/chị, nhóm đã ghi nhận yêu cầu xuất dữ liệu sang công cụ kế toán và thông tin rằng có mẫu cố định; điều kiện của mẫu chưa được xác nhận, hiện chưa có quyết định triển khai hoặc lịch phát hành.” Không nói nhóm đang nghiên cứu vì đầu vào chỉ cho biết đã ghi nhận.

Không có một đáp án duy nhất cho các giả thuyết nhu cầu. Bài làm tốt giữ rõ điều đã biết, đề xuất phép kiểm chứng có thể loại diễn giải sai và phản hồi đúng trạng thái thực tế, thay vì đoán trúng một “động cơ ẩn”.

</details>

## Câu hỏi tự kiểm tra

1. Dấu hiệu nào giúp phân biệt mô tả nhu cầu với mô tả tính năng đã được đổi tên?
2. Vì sao người gửi đồng ý với câu diễn đạt lại chưa đủ để cam kết xây giải pháp?
3. Hai yêu cầu cùng nhắc Excel có nhất thiết thuộc cùng một nhu cầu không? Căn cứ nào để tách hoặc gộp?
4. Khi nào một giải pháp được khách hàng nêu có thể trở thành ràng buộc hợp lệ, thay vì chỉ là phương án?
5. Điều gì có thể xảy ra nếu dùng lượt tải tệp làm chỉ số duy nhất về thành công?
6. Khi một chức năng đã cam kết bị hỏng và đang chặn công việc, có nên bắt đầu bằng chuỗi hỏi sâu nhu cầu không? Vì sao?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Mô tả nhu cầu nêu người dùng, bối cảnh, công việc/kết quả và trở ngại; thường cho phép nhiều cách đáp ứng. “Cần nút xuất nhanh hơn” vẫn chỉ định phương tiện. Thử bỏ tên tính năng mà vẫn giữ được công việc để phát hiện việc đổi tên hình thức.
2. Sự đồng ý chỉ xác nhận cách hiểu trong một trường hợp. Nhóm còn phải kiểm chứng phạm vi, nguyên nhân, hiệu quả phương án và giá trị so với chi phí trước khi cam kết.
3. Không. Căn cứ là công việc, vai trò, thời điểm, đầu ra và ràng buộc có bằng chứng. Đối soát cuối ca và nhập dữ liệu vào công cụ khác nên tách; nhiều tên tính năng có thể gộp về một nhu cầu nếu cùng công việc đã được xác minh.
4. Khi người có thẩm quyền xác nhận nó là điều kiện thực sự phải đáp ứng trong phạm vi cụ thể, chẳng hạn cấu trúc tệp bên nhận bắt buộc sử dụng. Cần giữ dấu vết xác nhận; lời thuật lại hoặc sức nặng thương mại tự nó chưa biến đề xuất thành ràng buộc.
5. Lượt tải có thể tăng vì tải lại khi dữ liệu sai, làm nhóm báo thành công trong khi người dùng vẫn không hoàn tất việc. Cần ghép tín hiệu sử dụng với độ đúng, thời gian hoàn tất và chỉ số bảo vệ.
6. Không để chuỗi hỏi sâu trì hoãn xử lý sự cố. Trước hết ghi nhận triệu chứng, mức ảnh hưởng và chuyển quy trình khắc phục; việc khám phá sâu có thể làm sau hoặc song song mà không buộc người dùng chứng minh lại nhu cầu dùng chức năng đã cam kết.

</details>

## Checklist nghiệm thu / rà soát

Trước khi chuyển yêu cầu sang ưu tiên hoặc bàn giao phép thử, xác nhận từng điều kiện:

- [ ] Lời yêu cầu gốc còn nguyên, có nguồn, thời điểm và vai trò người gửi để truy vết.
- [ ] Hồ sơ phân biệt người yêu cầu, người thực hiện, người nhận đầu ra và bên đặt ràng buộc nếu khác nhau.
- [ ] Mô tả nhu cầu nêu rõ bối cảnh, công việc và kết quả, không chỉ đổi tên một nút hoặc định dạng.
- [ ] Dữ kiện, diễn giải và điều chưa biết được ghi riêng; mỗi khẳng định về nhu cầu có bằng chứng hoặc nhãn giả thuyết.
- [ ] Các ràng buộc bắt buộc có phạm vi và nguồn xác nhận có thẩm quyền; thông tin thuật lại vẫn được đánh dấu chưa xác minh.
- [ ] Tổng hợp nêu kỳ thu thập, số lượt, người và tổ chức duy nhất; không suy tỷ lệ vượt phạm vi mẫu.
- [ ] Có nhiều phương án được so sánh theo cùng kết quả cần đạt, kể cả chức năng hiện có hoặc thay đổi quy trình khi phù hợp.
- [ ] Phép thử tiếp theo có câu hỏi chưa chắc, nhiệm vụ, đầu ra kỳ vọng, người chịu trách nhiệm và điều kiện dừng cụ thể.
- [ ] Đã định nghĩa chỉ số kết quả, cách xác minh độ đúng và cách xử lý dữ liệu thiếu hoặc ràng buộc khác ở nhóm ngoại lệ.
- [ ] Dữ liệu nghiên cứu/nguyên mẫu được giới hạn theo quyền; thông điệp phản hồi nêu đúng trạng thái, không thêm ngày phát hành hay việc chưa được quyết định.

## Kết luận

Yêu cầu tính năng là một điểm khởi đầu giàu thông tin. Giá trị của phản hồi tăng lên khi nhóm hiểu được công việc, bối cảnh, trở ngại, kết quả mong muốn và ràng buộc phía sau nó.

Giữ lời khách hàng như bằng chứng, giữ cách diễn giải như giả thuyết và kiểm chứng trước khi cam kết. Khi đó, nhóm có thể chọn giữ nguyên giải pháp được đề nghị, điều chỉnh nó, chọn cách khác hoặc chưa ưu tiên, với lý do rõ ràng và có thể kiểm tra bằng kết quả người dùng đạt được.

## Tài liệu tham khảo

1. [GOV.UK Service Manual — Learning about users and their needs](https://www.gov.uk/service-manual/user-research/start-by-learning-user-needs).
   Tra cứu cách viết và kiểm chứng nhu cầu dựa trên nghiên cứu, tập trung vào vấn đề thay vì giải pháp và liên kết nhu cầu với công việc phát triển.
2. [GOV.UK Service Manual — Using in-depth interviews](https://www.gov.uk/service-manual/user-research/using-in-depth-interviews).
   Tra cứu cách chuẩn bị phỏng vấn, đặt câu hỏi mở/trung lập và khai thác câu chuyện cụ thể để tìm công việc phía sau lời đề nghị.
3. [GOV.UK Service Manual — Analyse a research session](https://www.gov.uk/service-manual/user-research/analyse-a-research-session).
   Tra cứu cách tách điều quan sát được khỏi diễn giải, nhóm quan sát thành chủ đề và dùng kết quả để chọn hành động hoặc câu hỏi nghiên cứu tiếp theo.
