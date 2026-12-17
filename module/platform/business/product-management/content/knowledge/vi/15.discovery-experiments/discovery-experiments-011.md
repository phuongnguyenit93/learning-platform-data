# Tổng hợp kết quả thành quyết định tiếp tục, điều chỉnh hoặc dừng

> **Trọng tâm bài học:** Tổng hợp bằng chứng khám phá thành quyết định tiếp tục, điều chỉnh hoặc dừng một phạm vi đầu tư cụ thể. **Nguyên tắc cốt lõi:** Kiểm tra tính hợp lệ và giới hạn bảo vệ trước khi đối chiếu tiêu chí đã đặt; mọi quyết định phải có hành động, người chịu trách nhiệm và điều kiện xem xét lại.

## Mục tiêu học tập

- Phân biệt quyết định tiếp tục, điều chỉnh và dừng với trạng thái chưa đủ bằng chứng.
- Tổng hợp quan sát theo giả thuyết, chỉ rõ đơn vị đo, mẫu số và giới hạn suy luận.
- Tính mức đạt đồng thời và đối chiếu với tiêu chí đã đặt trước mà không đổi mẫu số sau thử nghiệm.
- Xử lý bằng chứng mâu thuẫn, phép đo hỏng và vi phạm giới hạn bảo vệ bằng hành động phù hợp.
- Viết bản ghi quyết định có phạm vi, mức đầu tư tiếp theo, người phụ trách và mốc đánh giá lại.

Một nhóm sản phẩm có thể hoàn thành nhiều cuộc phỏng vấn, thử nguyên mẫu và chạy thử tính năng mà vẫn chưa biết nên làm gì tiếp theo. Vấn đề thường không nằm ở thiếu dữ liệu, mà ở chỗ dữ liệu chưa được nối với một quyết định cụ thể.

Trong quản lý sản phẩm, khám phá không kết thúc bằng danh sách phát hiện hay một bản trình bày đẹp. Đầu ra cần là một lựa chọn có căn cứ: tiếp tục đầu tư ở mức nào, điều chỉnh điều gì, hoặc dừng hướng nào để dành nguồn lực cho cơ hội khác. Lựa chọn đó phải nối được vấn đề của người dùng, giả thuyết giá trị, cách định vị, chi phí phát triển và những điều còn chưa biết.

Bài học này hướng dẫn cách biến kết quả thử nghiệm khám phá thành quyết định có thể thực hiện, giải thích và xem xét lại. Mọi tình huống và số liệu minh họa dưới đây đều là giả định phục vụ học tập, không phải chuẩn ngành hay dữ liệu thị trường.

## 1. Bắt đầu từ quyết định, không bắt đầu từ tập slide

Trước khi tổng hợp, viết lại câu hỏi mà nhóm thực sự cần trả lời. “Người dùng có thích ý tưởng này không?” quá rộng và không xác định được hành động. Một câu hỏi tốt hơn là:

> Có nên dành hai tuần tiếp theo để kiểm chứng phiếu bàn giao cuối ca cho cửa hàng nhỏ, thay vì xây ngay phiên bản hỗ trợ toàn bộ chuỗi cửa hàng?

Câu hỏi này làm rõ đối tượng, khoản đầu tư sắp tới và phương án thay thế. Nó cũng ngăn một kết quả hẹp bị diễn giải thành quyền triển khai rộng.

### Ba quyết định cần phân biệt

| Quyết định | Ý nghĩa trong khám phá | Không đồng nghĩa với |
|---|---|---|
| Tiếp tục | Bằng chứng đủ để thực hiện một bước đầu tư tiếp theo đã xác định | Đã chứng minh sản phẩm sẽ thành công hoặc được phép ra mắt đại trà |
| Điều chỉnh | Giữ phần cơ hội còn hợp lý nhưng thay đổi một giả thuyết, phân khúc, giải pháp, thông điệp hoặc cách kiểm chứng | Đổi tiêu chí sau khi biết kết quả để tuyên bố thử nghiệm thành công |
| Dừng | Không tiếp tục đầu tư vào hướng đang xét theo điều kiện hiện tại | Khẳng định mọi người dùng đều không có vấn đề, hoặc không bao giờ được xem xét lại |

Có thể dừng một giải pháp nhưng tiếp tục nghiên cứu vấn đề; dừng một phân khúc nhưng giữ phân khúc khác; hoặc tiếp tục khám phá nhưng chưa đưa tính năng vào lộ trình phát triển. Vì vậy, mọi quyết định đều cần ghi rõ **phạm vi bị tác động**.

“Chưa đủ bằng chứng” là mô tả trạng thái hiểu biết, không phải quyết định hoàn chỉnh. Nhóm vẫn phải chọn: kiểm chứng thêm điều gì với ngân sách giới hạn, điều chỉnh thử nghiệm vì thiết kế hiện tại không trả lời được câu hỏi, hoặc dừng vì chi phí học thêm không đáng với cơ hội.

### Luồng tổng hợp để ra quyết định

```mermaid
flowchart TD
    A["Chốt câu hỏi và phạm vi đầu tư"] --> B["Gom bằng chứng theo giả thuyết"]
    B --> C{"Có vi phạm bảo vệ nghiêm trọng?"}
    C -->|Có| D["Tạm dừng hoạt động liên quan và khắc phục"]
    C -->|Không phát hiện trong phạm vi kiểm tra| E{"Phép kiểm chứng đủ hợp lệ?"}
    E -->|Không| F["Sửa cách kiểm chứng trong ngân sách cho phép"]
    E -->|Có| G["Đối chiếu tiêu chí đã đặt trước"]
    G --> H{"Đạt điều kiện cốt lõi?"}
    H -->|Có, rủi ro còn lại chấp nhận được| I["Tiếp tục bước đầu tư đã giới hạn"]
    H -->|Không| J{"Có giả thuyết hẹp đáng kiểm chứng thêm?"}
    J -->|Có và còn nguồn lực| K["Điều chỉnh giả thuyết rồi kiểm chứng lại"]
    J -->|Không hoặc chi phí học thêm không đáng| L["Dừng hướng hiện tại và giải phóng nguồn lực"]
```

Luồng này không thay người chịu trách nhiệm quyết định. Nhánh sửa phép kiểm chứng chỉ được chạy khi có ngân sách và cách tạo bằng chứng tốt hơn; nếu không, nhóm vẫn phải dừng hoặc hoãn phạm vi đầu tư đang xét, thay vì nghiên cứu vô hạn.

## 2. Gom bằng chứng theo giả thuyết

Đừng tổng hợp bằng cách kể lại tuần tự tất cả hoạt động. Hãy tổ chức theo các điều phải đúng để cơ hội sản phẩm đáng được theo đuổi.

Một hướng sản phẩm thường chứa ít nhất các giả thuyết sau:

- **Vấn đề:** người dùng cụ thể gặp một trở ngại đủ thường xuyên hoặc đủ nghiêm trọng.
- **Giá trị:** giải pháp tạo ra kết quả tốt hơn cách họ đang làm.
- **Khả dụng:** người dùng có thể hoàn thành công việc với giải pháp.
- **Khả thi:** nhóm có thể vận hành và cung cấp giải pháp trong điều kiện thực tế.
- **Bền vững kinh doanh:** cách cung cấp giá trị có khả năng phù hợp với nguồn lực, chi phí và mô hình thu giá trị.

Không phải thử nghiệm nào cũng kiểm chứng tất cả các giả thuyết. Thử nguyên mẫu có thể cho thấy người dùng tìm được nút xác nhận nhưng không chứng minh họ sẽ dùng hằng tuần. Bấm vào trang giới thiệu cho biết phản ứng với lời hứa trong bối cảnh đó, không tự động chứng minh nhu cầu trả tiền. Việc một người nói sẵn lòng mua cũng chưa tương đương với hành vi mua thực tế.

### Sổ bằng chứng tối thiểu

| Trường | Nội dung cần ghi |
|---|---|
| Giả thuyết | Điều cụ thể nhóm muốn tăng hoặc giảm độ tin cậy |
| Bối cảnh | Ai tham gia, ở đâu, khi nào, được tuyển và hướng dẫn ra sao |
| Phương pháp | Phỏng vấn, quan sát, thử nguyên mẫu, chạy thử có hỗ trợ hoặc phương pháp khác |
| Quan sát | Hành vi, số đo, sự kiện hoặc lời kể thu được |
| Mẫu số và đơn vị | Số người, cửa hàng, phiên hay giao dịch; đơn vị nào là đơn vị ra quyết định |
| Diễn giải | Quan sát ủng hộ hoặc phản bác giả thuyết như thế nào |
| Giới hạn | Sai lệch tuyển mẫu, thiếu theo dõi, hỗ trợ thủ công, ảnh hưởng của bối cảnh |
| Hệ quả | Kết quả làm thay đổi lựa chọn tiếp theo ra sao |

Tách **quan sát** khỏi **diễn giải** và **đề xuất**:

- Quan sát: 5 trong 8 cửa hàng đạt điều kiện sử dụng đã định trước.
- Diễn giải: chưa đạt ngưỡng tiếp tục cho phạm vi cả hai loại cửa hàng; có tín hiệu khác nhau giữa các nhóm.
- Đề xuất: không mở rộng phạm vi ngay; kiểm chứng lại một giả thuyết hẹp hơn ở cửa hàng nhỏ.

Nếu viết “người dùng rất cần tính năng” ngay ở cột quan sát, nhóm đã giấu một kết luận vào dữ liệu gốc. Người đọc sẽ khó kiểm tra liệu kết luận đó có thực sự đi theo bằng chứng hay không.

## 3. Kiểm tra chất lượng trước khi đếm kết quả

Một chỉ số đẹp từ phép đo sai không tốt hơn một chỉ số xấu từ phép đo đúng. Trước khi dùng kết quả để quyết định, cần xác định bằng chứng có trả lời được câu hỏi hay không.

### 3.1. Kiểm tra tính hợp lệ của phép kiểm chứng

Đặt các câu hỏi:

1. Người tham gia có thuộc phân khúc được nêu trong giả thuyết không?
2. Họ có thực sự gặp tình huống sử dụng, hay chỉ đang làm một nhiệm vụ do người nghiên cứu yêu cầu?
3. Họ có cơ hội thực hiện hành vi cần đo không?
4. Sự kiện đo lường có được ghi nhận đúng và đầy đủ không?
5. Người hướng dẫn có vô tình giải thích đáp án, làm thay hoặc thúc ép hoàn thành không?
6. Có thay đổi về giá, khuyến khích, quy trình, nhân sự hoặc mùa vụ ảnh hưởng đến kết quả không?
7. Người bỏ cuộc hoặc không trả lời có bị loại khỏi báo cáo mà không giải thích không?

Nếu thiết bị đo không ghi được hành vi, không được quy việc thiếu dữ liệu thành “người dùng không có nhu cầu”. Nếu người tham gia không thuộc đối tượng mục tiêu, kết quả cũng không thể trực tiếp phủ định giả thuyết về đối tượng đó. Trong các trường hợp này, việc cần điều chỉnh có thể là **thiết kế thử nghiệm**, chưa chắc là sản phẩm.

Phân biệt thêm:

- **Không đạt:** phép kiểm chứng đủ hợp lệ, nhưng kết quả không đạt tiêu chí đã đặt ra.
- **Chưa kết luận được:** bằng chứng thiếu hoặc phép kiểm chứng không đủ khả năng phân biệt các giải thích quan trọng.
- **Có tín hiệu tích cực:** một số kết quả đi theo hướng kỳ vọng, nhưng chưa đủ căn cứ cho phạm vi quyết định lớn hơn.

### 3.2. Không làm phình kích thước mẫu

Tám cửa hàng có thể tạo ra hàng trăm lượt thao tác, nhưng hàng trăm lượt đó không tự động tương đương hàng trăm cửa hàng độc lập. Những lượt trong cùng một cửa hàng chịu chung quản lý, quy trình và thói quen. Nếu quyết định là mở rộng sang cửa hàng mới, cần nhìn vào sự khác biệt giữa các cửa hàng, không chỉ tổng số thao tác.

Tương tự, hai báo cáo cùng dùng một nhóm người tham gia không phải hai nguồn xác nhận hoàn toàn độc lập. Một lời khen được lặp lại ở bản ghi phỏng vấn, slide tổng hợp và báo cáo bán hàng vẫn là một quan sát ban đầu.

### 3.3. Xem xét độ tin cậy mà không tạo sự chính xác giả

Với mẫu định tính nhỏ, nên mô tả độ rõ của cơ chế, sự nhất quán giữa các trường hợp và giới hạn tuyển mẫu. Không chuyển số lần một chủ đề được nhắc trong phỏng vấn thành tỷ lệ nhu cầu của toàn thị trường.

Với số liệu định lượng, nêu cả tử số và mẫu số, định nghĩa chỉ số, cửa sổ quan sát và dữ liệu thiếu. Chỉ dùng kết luận về ý nghĩa thống kê khi thiết kế và phân tích thực sự hỗ trợ kết luận đó. Một tỷ lệ cao trong một nhóm chạy thử nhỏ vẫn có thể biến động mạnh nếu tuyển thêm vài đơn vị khác.

Thay vì viết “đã xác thực với độ tin cậy 90%” mà không có cách tính, có thể viết:

> Bằng chứng hiện đủ để kiểm chứng tiếp ở phạm vi hẹp. Chưa đủ để ước lượng tỷ lệ chấp nhận trên toàn bộ phân khúc, vì mẫu nhỏ và được tuyển qua quan hệ sẵn có.

## 4. Đối chiếu với tiêu chí, không thương lượng lại kết quả

Tiêu chí quyết định nên được thống nhất trước khi quan sát kết quả. Nếu chưa có tiêu chí từ đầu, hãy nói rõ việc này và dùng kết quả để thiết kế bước xác nhận tiếp theo; đừng trình bày một ngưỡng đặt sau như một cam kết có từ trước.

Có ba lớp tiêu chí hữu ích:

### Điều kiện cốt lõi

Đây là những điều phải đạt để tiếp tục với phạm vi đã chọn. Ví dụ, đủ số cửa hàng lặp lại việc sử dụng và nhận được cải thiện có ý nghĩa đối với công việc thực tế.

### Giới hạn bảo vệ

Đây là những điều không được vi phạm dù chỉ số chính có đẹp. Ví dụ, không để tài khoản của cửa hàng này xem dữ liệu của cửa hàng khác; hoặc không làm mất bản bàn giao đã xác nhận. Mức nghiêm trọng, cách phát hiện và cách xử lý phải được định nghĩa phù hợp với rủi ro trước khi chạy.

Một vi phạm nghiêm trọng có thể buộc tạm dừng thử nghiệm để bảo vệ người dùng và khắc phục. Không được lấy điểm hài lòng cao để bù trừ cho vi phạm này. Việc có thể thử lại sau khắc phục là một quyết định riêng.

### Câu hỏi học thêm

Đây là những điều cần hiểu để chọn bước tiếp theo: vì sao nhóm này dùng tốt hơn nhóm kia, bước nào cần hỗ trợ, chi phí vận hành nằm ở đâu. Chúng giúp định hướng điều chỉnh nhưng không nên bị dùng để thay thế một điều kiện cốt lõi chưa đạt.

| Kết quả quan sát | Hướng xử lý thường phù hợp |
|---|---|
| Điều kiện cốt lõi đạt, giới hạn bảo vệ được giữ, rủi ro còn lại phù hợp với bước đầu tư kế tiếp | Tiếp tục ở phạm vi đã định, kèm việc cần theo dõi |
| Có giá trị ở một phần bối cảnh nhưng cơ chế hoặc phân khúc còn chưa rõ | Điều chỉnh một giả thuyết rõ ràng rồi kiểm chứng lại |
| Phép đo hỏng hoặc tuyển sai đối tượng | Điều chỉnh cách kiểm chứng; chưa kết luận về nhu cầu |
| Giả thuyết quan trọng bị phản bác lặp lại bởi bằng chứng phù hợp | Dừng hướng hiện tại hoặc quay về xác định lại vấn đề |
| Rủi ro nghiêm trọng vượt giới hạn bảo vệ | Tạm dừng hoạt động liên quan, khắc phục và đánh giá lại trước khi tiếp tục |

Bảng trên là khung suy nghĩ, không phải thuật toán tự động. Cùng một mức bất định có thể chấp nhận được với nguyên mẫu dễ bỏ đi nhưng không phù hợp với khoản đầu tư nhiều tháng hoặc thay đổi khó đảo ngược.

## 5. Tổng hợp các nguồn mâu thuẫn

Kết quả khám phá thường không đồng thuận hoàn toàn. Người dùng có thể nói thích ý tưởng nhưng không quay lại sử dụng. Một nhóm hoàn thành nhiệm vụ rất nhanh nhưng thấy giải pháp không đáng mua. Những khác biệt này là thông tin, không phải phần nhiễu cần xóa khỏi báo cáo.

### Quy trình xử lý

**Bước 1: Kiểm tra xem các nguồn có đang trả lời cùng một câu hỏi không.** Phỏng vấn về khó khăn, thử nguyên mẫu về khả dụng và thử giá về hành vi trả tiền có thể đều đúng nhưng đo những điều khác nhau.

**Bước 2: So sánh người tham gia và bối cảnh.** Nhóm quản lý một cửa hàng không nhất thiết có nhu cầu giống nhóm điều phối cả chuỗi. Người được tặng phần thưởng lớn có thể hành xử khác người dùng tự nguyện.

**Bước 3: Tìm cơ chế giải thích.** “Khác nhau theo phân khúc” chưa đủ. Cần giả thuyết về nguyên nhân, chẳng hạn cửa hàng lớn phải xin xác nhận từ nhiều vai trò trong khi nguyên mẫu chỉ hỗ trợ một người duyệt.

**Bước 4: Xác định giải thích nào có thể kiểm chứng với chi phí hợp lý.** Nếu hai giải thích dẫn đến cùng một hành động, chưa cần tốn thêm công để phân biệt ngay. Nếu chúng dẫn đến hai hướng sản phẩm khác nhau, việc phân biệt có thể rất có giá trị.

**Bước 5: Giữ cả bằng chứng phản bác trong quyết định.** Ghi trường hợp không phù hợp và giới hạn của giải thích mới. Không chỉ trích dẫn những câu nói thuận chiều.

Không có thứ bậc bằng chứng cứng áp dụng cho mọi câu hỏi. Với việc người dùng đã làm gì, quan sát hành vi trong điều kiện phù hợp thường trực tiếp hơn lời hứa về hành vi tương lai. Với nguyên nhân họ lo ngại hoặc cách họ hiểu vấn đề, trao đổi định tính có thể cần thiết. Chọn bằng chứng theo câu hỏi thay vì chỉ ưu tiên nguồn có nhiều con số hơn.

## 6. Sản phẩm mẫu: quyết định cho phiếu bàn giao cuối ca

### 6.1. Cơ hội và thiết kế ban đầu

Một nhóm đang phát triển công cụ phối hợp công việc cho cửa hàng bán lẻ. Ý tưởng là phiếu bàn giao cuối ca giúp ca sau biết việc còn tồn, thay cho nhiều tin nhắn rời rạc.

Trước đó, nhóm phỏng vấn 12 người quản lý và ghi nhận lời kể về các lần bàn giao bị thiếu thông tin. Kết quả này giúp đặt giả thuyết vấn đề, nhưng không dùng để ước lượng quy mô thị trường. Nhóm chuyển sang chạy thử giải pháp trong công việc thật.

Thử nghiệm giả định có các điều kiện:

- Tuyển 8 cửa hàng: 6 cửa hàng nhỏ và 2 cửa hàng lớn, đều có bàn giao ca thường xuyên.
- Mỗi cửa hàng có 10 ca đóng cửa được theo dõi ở giai đoạn trước và 10 ca đóng cửa ở giai đoạn chạy thử trong hai tuần tiếp theo.
- Đơn vị đánh giá chính là **cửa hàng**. Các ca trong cùng cửa hàng không được tính là các cửa hàng độc lập.
- Một cửa hàng đạt điều kiện khi vừa sử dụng phiếu ở ít nhất 8/10 ca thử, vừa giảm ít nhất 20% thời gian bàn giao trung vị so với giai đoạn trước.
- Thời gian ở giai đoạn thử được ghi cho cả 10 ca, kể cả ca quay về cách làm cũ và thời gian chuyển đổi cách làm. Nhóm không chỉ chọn các ca đã dùng phiếu thành công.
- Tiếp tục khám phá với phạm vi gồm cả hai loại cửa hàng nếu ít nhất 6/8 cửa hàng đạt đồng thời hai điều kiện trên, và không vi phạm giới hạn bảo vệ.
- Giới hạn bảo vệ: không có sự cố được xác minh về lộ dữ liệu giữa các cửa hàng hoặc mất bản bàn giao đã xác nhận. Nhóm có kiểm tra theo kịch bản và kênh tiếp nhận sự cố; không chỉ dựa vào việc không ai chủ động phàn nàn.
- Nhân sự thử nghiệm hướng dẫn ban đầu và giải đáp khi cần, nhưng không nhập phiếu thay người dùng. Mức hỗ trợ phát sinh được ghi lại.

Các ngưỡng 8/10, 20% và 6/8 là tiêu chí học tập đã chọn cho ví dụ, không phải quy tắc chung cho mọi sản phẩm.

### 6.2. Kết quả

| Cửa hàng | Loại | Ca dùng phiếu / 10 ca | Trung vị trước, phút | Trung vị khi thử, phút | Giảm thời gian | Đạt đồng thời? |
|---|---|---:|---:|---:|---:|---|
| A | Nhỏ | 8/10 | 12 | 8 | 33,3% | Có |
| B | Nhỏ | 8/10 | 15 | 10 | 33,3% | Có |
| C | Nhỏ | 9/10 | 10 | 8 | 20,0% | Có |
| D | Nhỏ | 8/10 | 20 | 12 | 40,0% | Có |
| E | Nhỏ | 10/10 | 10 | 7 | 30,0% | Có |
| F | Nhỏ | 4/10 | 12 | 13 | −8,3% | Không |
| G | Lớn | 3/10 | 15 | 18 | −20,0% | Không |
| H | Lớn | 2/10 | 20 | 20 | 0,0% | Không |

Cách tính mức giảm cho từng cửa hàng:

```text
Mức giảm (%) = (Trung vị trước − Trung vị khi thử) / Trung vị trước × 100

Cửa hàng A: (12 − 8) / 12 × 100 ≈ 33,3%
Cửa hàng G: (15 − 18) / 15 × 100 = −20,0%
```

Giá trị âm nghĩa là thời gian tăng. Ví dụ tại G, thời gian tăng 20% so với giai đoạn trước.

Tổng hợp đúng:

- 5/8 cửa hàng đạt đồng thời, tương đương 62,5%, thấp hơn tiêu chí 6/8, tương đương 75%.
- Trong 6 cửa hàng nhỏ, 5 cửa hàng đạt, tương đương khoảng 83,3%.
- Trong 2 cửa hàng lớn, không cửa hàng nào đạt. Hai trường hợp không đủ để khẳng định mọi cửa hàng lớn đều không phù hợp.
- Không phát hiện sự cố thuộc giới hạn bảo vệ trong phạm vi theo dõi và kiểm tra của thử nghiệm. Kết quả này không chứng minh hệ thống không còn rủi ro.
- Bốn cửa hàng cần hỗ trợ hơn 15 phút mỗi ngày trong một số ngày thử. Mức hỗ trợ này cần được điều tra trước khi suy rộng về chi phí phục vụ.

Không nên cộng số ca dùng phiếu rồi dùng tỷ lệ đó thay cho điều kiện cấp cửa hàng. Tổng cộng 52/80 ca dùng phiếu, tương đương 65%, trả lời một câu hỏi khác với “bao nhiêu cửa hàng đạt đồng thời hai điều kiện”. Hai mẫu số đều có ích nếu được đặt tên đúng, nhưng không được thay thế cho nhau để làm đẹp kết quả.

### 6.3. Bằng chứng giải thích

Quan sát bổ sung cho thấy ở G và H có nhiều người cần xác nhận cùng một phiếu, trong khi nguyên mẫu chỉ hỗ trợ một người xác nhận. Cửa hàng F thường đổi người phụ trách ca, khiến bước bắt đầu phiếu bị bỏ qua. Một số cửa hàng nhỏ hoàn thành tốt sau hướng dẫn nhưng vẫn cần hỏi lại về cách ghi việc chưa xong.

Những quan sát này tạo ra hai giả thuyết mới:

1. Quy trình một người xác nhận có thể phù hợp hơn với cửa hàng nhỏ có người phụ trách ổn định.
2. Hỗ trợ nhiều vai trò và bàn giao trách nhiệm có thể là điều kiện cần ở bối cảnh phức tạp hơn.

Chưa được xem đây là các nguyên nhân đã chứng minh. Sự khác biệt còn có thể liên quan đến quy mô công việc, mức quan tâm của quản lý, việc tuyển mẫu hoặc thời điểm đo.

Đặc biệt, thiết kế trước–sau không có nhóm đối chứng chưa loại trừ tác động của việc làm quen, thay đổi khối lượng công việc hay việc được quan sát. Vì vậy, viết “thời gian giảm trong giai đoạn thử” chính xác hơn viết “tính năng gây ra toàn bộ mức giảm”.

### 6.4. Quyết định hợp lý

**Điều chỉnh phạm vi và kiểm chứng tiếp ở nhóm cửa hàng nhỏ; chưa xây phiên bản cho mọi loại cửa hàng.**

Lập luận:

- Phạm vi ban đầu không đạt điều kiện 6/8. Không được kết luận thử nghiệm đạt chỉ vì một nhóm con có kết quả cao hơn.
- Có tín hiệu giá trị ở nhóm nhỏ, nhưng mức 5/6 là mô tả từ phân tích phân khúc của lần thử này, chưa đủ để xác nhận giả thuyết mới trên nhóm đó.
- Chi phí hỗ trợ và nguyên nhân bỏ dùng còn chưa rõ, trong khi khả năng tự vận hành là điều kiện quan trọng để phục vụ nhiều cửa hàng.
- Xây hỗ trợ nhiều vai trò ngay sẽ tăng phạm vi giải pháp trước khi biết giá trị đó đáng theo đuổi hay không.

Bước kế tiếp có thể là kiểm chứng một luồng phiếu đơn giản hơn, với cửa hàng nhỏ mới, không nhập thay và có giới hạn hỗ trợ rõ ràng. Nhóm phải viết lại tiêu chí trước khi bắt đầu. Không cần đồng thời thêm nhiều tính năng chỉ để tránh cảm giác đang dừng lại.

### 6.5. Sản phẩm đầu ra hoàn chỉnh: hồ sơ quyết định và quy tắc nghiệm thu

Bảng sau là hồ sơ chốt cho chính thử nghiệm ở mục 6.1–6.4, không phải bằng chứng của lần thử mới. T0 là thời điểm kết thúc hai tuần chạy thử; các phân công và giới hạn tiếp theo là lựa chọn giả định của nhóm trong ví dụ.

| Trường hồ sơ | Nội dung đã chốt |
|---|---|
| Câu hỏi | Có đầu tư xây phiếu cho cả cửa hàng nhỏ và lớn ngay sau lần thử này không? |
| Căn cứ gốc | Bảng A–H ở mục 6.2: 5/8 đạt đồng thời so với ngưỡng 6/8; 5/6 ở nhóm nhỏ là tín hiệu phân nhóm; 52/80 là tỷ lệ ca dùng phiếu, không thay chỉ số cấp cửa hàng. |
| Chất lượng và rủi ro | Dữ liệu có đủ các ca theo thiết kế; chưa phát hiện vi phạm bảo vệ qua kiểm tra đã nêu. Thiết kế trước–sau không xác định riêng tác động nhân quả; hỗ trợ cao ở 4/8 cửa hàng có thể làm sai kỳ vọng về khả năng tự vận hành. |
| Quyết định và phạm vi | ĐIỀU CHỈNH: chưa xây cho cả hai loại cửa hàng; chuẩn bị phép kiểm chứng mới về phiếu một người xác nhận ở cửa hàng nhỏ chưa tham gia. Không gọi lần thử cũ là đạt. |
| Phương án không chọn | Không mở rộng ngay vì 5/8 dưới ngưỡng; chưa dừng toàn bộ nghiên cứu vấn đề vì còn tín hiệu giá trị cần xác nhận ở phạm vi hẹp. |
| Người chốt và việc kế tiếp | Người phụ trách sản phẩm chịu trách nhiệm quyết định. Trong tối đa hai tuần từ T0, phối hợp người nghiên cứu hoàn tất kế hoạch mới, tiêu chí giá trị, lặp lại sử dụng, trần hỗ trợ và kiểm tra bảo vệ; chưa tuyển hoặc chạy khi kế hoạch chưa được duyệt. |
| Cam kết nguồn lực | Chỉ dành tối đa một người phụ trách sản phẩm và một người nghiên cứu trong hai tuần chuẩn bị; chưa cấp nguồn lực phát triển luồng nhiều người xác nhận. Đến hạn phải xem xét lại, không tự gia hạn. |
| Cập nhật công việc | Gỡ cam kết triển khai rộng khỏi lộ trình hiện hành; chuyển hạng mục nhiều người xác nhận ra khỏi phạm vi đang làm. Lưu bảng A–H, ghi chép quan sát và nhật ký hỗ trợ cùng hồ sơ, chỉ cho người có quyền xem bằng chứng nghiên cứu truy cập. |
| Điều kiện mở lại | Chỉ duyệt chạy thử mới khi có kế hoạch đo và ngân sách riêng. Nếu không thiết kế được phép kiểm chứng khả thi trong hai tuần, dừng khoản chuẩn bị này; nếu lần thử hợp lệ tiếp theo không giữ được giá trị ở trần hỗ trợ đã đặt trước, dừng giải pháp hiện tại theo tiêu chí mới. |

**Quy tắc nghiệm thu bản quyết định**, áp dụng cho hồ sơ này:

| Given: Dữ kiện đã xác minh | When: Khi cần chốt | Then: Kết quả phải ghi |
|---|---|---|
| 5/8 cửa hàng đạt; ngưỡng gốc là 6/8 | Đánh giá phạm vi gồm cả hai loại cửa hàng | Ghi “không đạt tiêu chí tiếp tục cho phạm vi ban đầu”, dù nhóm nhỏ có 5/6. |
| Có tín hiệu nhóm nhỏ nhưng chưa xác nhận độc lập | Đề xuất tập trung nhóm nhỏ | Ghi là giả thuyết mới; không biến phân tích sau thử nghiệm thành tiêu chí gốc. |
| Đã đến T0 cộng hai tuần mà chưa có kế hoạch khả thi | Xét tiếp khoản chuẩn bị | Dừng khoản chuẩn bị đã giới hạn; mọi gia hạn phải là một quyết định đầu tư mới có lý do. |
| Phát hiện một sự cố lộ dữ liệu giữa cửa hàng được xác minh | Đánh giá lại dù kết quả sử dụng tốt | Tạm dừng hoạt động liên quan, hạn chế tác hại và xử lý sự cố theo trách nhiệm của nhóm; chỉ xét thử lại sau khắc phục và đánh giá an toàn. |

**Ba điểm phân tích thiết kế:**

1. **Giữ mẫu số cấp cửa hàng:** quyết định phục vụ cửa hàng mới phải dựa trên đơn vị cửa hàng; 52 ca sử dụng không thể bù cho ba cửa hàng không đạt. Điều này giữ kết luận nhất quán với thiết kế ban đầu.
2. **Tách quyết định cũ khỏi giả thuyết mới:** 5/6 giúp chọn nơi học tiếp, không hợp thức hóa việc đổi ngưỡng. Tuyển cửa hàng nhỏ chưa tham gia giảm việc chỉ xác nhận lại nhóm đã quen sản phẩm và đội hỗ trợ.
3. **Cam kết nhỏ trước khi cấp nguồn lực xây dựng:** giới hạn hai tuần ở đây mua một kế hoạch kiểm chứng khả thi, không mua toàn bộ tính năng. Mốc hết hạn, người chốt và việc bỏ khỏi lộ trình làm quyết định thay đổi công việc thật.

**Nhánh ngoại lệ:** nếu phát hiện cửa hàng H có lỗi ghi thời gian, không tự loại H để nâng tỷ lệ. Giữ dấu vết dữ liệu gốc, đánh giá khả năng phục hồi số đo và ảnh hưởng đến kết luận; ghi phần thời gian của H là chưa xác định nếu không khôi phục được. H chỉ dùng phiếu 2/10 ca nên vẫn không đạt điều kiện sử dụng, bất kể thời gian được phục hồi thế nào; với các dữ kiện khác giữ nguyên, số cửa hàng đạt đồng thời vẫn là 5/8. Nếu lỗi tương tự ảnh hưởng nhiều cửa hàng, phải đánh giá lại tính hợp lệ chung trước khi dùng bảng quyết định.

## 7. Chọn bước tiếp theo theo giá trị của việc học

Sau tổng hợp, danh sách “cần nghiên cứu thêm” thường dài hơn khả năng thực hiện. Câu hỏi ưu tiên là:

> Điều chưa biết nào, nếu được làm rõ, có khả năng đổi quyết định quan trọng nhất?

Đánh giá từng khoảng trống theo bốn yếu tố:

1. **Mức ảnh hưởng:** nếu giả thuyết sai, hướng sản phẩm có còn đáng làm không?
2. **Mức bất định:** bằng chứng hiện tại còn yếu ở đâu?
3. **Khả năng phân biệt:** có phép kiểm chứng thực tế nào tách được các giải thích không?
4. **Chi phí và rủi ro:** cần bao nhiêu thời gian, nguồn lực và tác động lên người tham gia?

Không nhất thiết phải biến bốn yếu tố này thành điểm tổng. Một phép tính có vẻ khách quan nhưng dùng trọng số tùy ý vẫn có thể che mất rủi ro cốt lõi. Dùng so sánh định tính minh bạch khi chưa có dữ liệu để lượng hóa.

Trong ví dụ bàn giao ca, kiểm tra khả năng dùng mà không cần hỗ trợ lặp lại có thể ảnh hưởng trực tiếp đến quyết định phát triển. Đổi màu nút gửi ít có khả năng giải đáp câu hỏi đó. Nếu nhóm lớn chưa phải đối tượng ưu tiên, việc nghiên cứu đầy đủ mọi biến thể xác nhận cũng chưa cần làm ngay.

### Mỗi bước tiếp theo cần có giới hạn

- Giả thuyết nào được kiểm chứng?
- Giữ nguyên và thay đổi yếu tố nào?
- Đối tượng nào đủ điều kiện tham gia?
- Quan sát hành vi nào, trong thời gian nào?
- Tiêu chí nào dẫn đến tiếp tục, điều chỉnh hoặc dừng?
- Mức nguồn lực tối đa là bao nhiêu?
- Ai có quyền quyết định khi tới mốc xem xét?

Nếu đạt giới hạn thời gian mà chưa có bằng chứng đủ, không tự động kéo dài. Nhóm cần ra quyết định mới dựa trên giá trị của việc học thêm, thay vì để thử nghiệm trở thành một dự án không có điểm kết thúc.

Chi phí đã bỏ ra không phải lý do độc lập để tiếp tục. Câu hỏi đúng là khoản đầu tư **từ bây giờ trở đi** còn đáng hơn các lựa chọn thay thế hay không. Những gì đã xây có thể giúp giảm chi phí bước tới, nhưng không làm một giả thuyết sai trở thành đúng.

## 8. Viết bản ghi quyết định có thể hành động

Một bản ghi tốt giúp người không tham dự nghiên cứu vẫn hiểu: nhóm đang quyết định gì, bằng chứng nào chi phối lựa chọn và điều gì có thể khiến nhóm đổi ý.

### Mẫu bản ghi

```text
Tên quyết định:
Ngày chốt và người chịu trách nhiệm:
Phạm vi: đối tượng, vấn đề, giải pháp, mức đầu tư đang xem xét

Giả thuyết quan trọng:
Tiêu chí đã đặt trước:
Cách kiểm chứng và đơn vị đo:

Kết quả chính: tử số/mẫu số, thời gian, hành vi, giới hạn bảo vệ
Bằng chứng phản bác hoặc mâu thuẫn:
Giới hạn và điều chưa biết:

Lựa chọn: TIẾP TỤC / ĐIỀU CHỈNH / DỪNG
Lý do chọn, so với ít nhất một phương án thay thế:
Việc làm tiếp, người phụ trách, thời hạn, giới hạn nguồn lực:
Việc chưa làm hoặc ngừng làm:
Điều kiện xem xét lại:
Nơi lưu bằng chứng liên quan:
```

### Bản ghi rút gọn cho tình huống

> **Quyết định:** điều chỉnh phạm vi sang kiểm chứng phiếu một người xác nhận ở cửa hàng nhỏ; chưa cam kết triển khai rộng.
>
> **Căn cứ:** 5/8 cửa hàng đạt đồng thời điều kiện sử dụng và thời gian, thấp hơn ngưỡng 6/8 đã đặt trước. Nhóm nhỏ có tín hiệu 5/6 nhưng đây chưa phải xác nhận độc lập cho phân khúc mới. Có nhu cầu hỗ trợ đáng kể tại 4/8 cửa hàng trong một số ngày.
>
> **Bước tiếp:** trong hai tuần kế tiếp, người phụ trách sản phẩm và nghiên cứu thiết kế một thử nghiệm mới với cửa hàng nhỏ chưa tham gia. Trước khi tuyển, thống nhất tiêu chí lặp lại sử dụng, giá trị công việc, giới hạn hỗ trợ và giới hạn bảo vệ. Không coi tuần hướng dẫn như bằng chứng tự vận hành.
>
> **Chưa làm:** chưa xây quy trình nhiều người xác nhận và chưa công bố tính năng đáp ứng mọi loại cửa hàng.
>
> **Xem xét lại:** nếu thử nghiệm tiếp vẫn không tạo giá trị khi giảm hỗ trợ, dừng hướng giải pháp hiện tại. Nếu phản hồi ở nhóm lớn cho thấy cơ hội riêng đủ hấp dẫn, mở một giả thuyết khám phá khác thay vì âm thầm mở rộng phạm vi thử này.

Bản ghi rút gọn chưa thay thế kế hoạch thử nghiệm mới. Nó xác định việc cần chuẩn bị và ai chịu trách nhiệm, không giả vờ rằng tiêu chí mới đã được kiểm chứng.

Quyết định cũng cần cập nhật công việc thực tế: thay đổi phạm vi trong danh sách ưu tiên, bỏ các hạng mục không còn hợp lý, ghi rõ trạng thái trên lộ trình và thông báo cho người liên quan. Nếu slide nói “điều chỉnh” nhưng nhóm vẫn triển khai toàn bộ phạm vi cũ, quyết định chưa có tác dụng.

## 9. Tổ chức cuộc họp quyết định mà không biến thành bỏ phiếu cảm tính

Nên gửi trước bản tổng hợp ngắn có kết quả, giới hạn và phương án. Dành thời gian cuộc họp cho những khác biệt ảnh hưởng đến hành động, không đọc lại toàn bộ ghi chép.

Một trình tự hữu ích:

1. Nhắc lại câu hỏi quyết định, khoản đầu tư và tiêu chí đã thống nhất.
2. Trình bày quan sát chính cùng dữ liệu phản bác quan trọng.
3. Tách bất đồng về dữ liệu, bất đồng về diễn giải và bất đồng về ưu tiên kinh doanh.
4. So sánh các lựa chọn, gồm cả không làm hoặc chuyển nguồn lực sang cơ hội khác.
5. Người có trách nhiệm chốt lựa chọn, phạm vi và lý do.
6. Ghi người thực hiện, thời hạn, điều kiện dừng và mốc xem xét lại.

Phân biệt ba loại bất đồng giúp tránh nghiên cứu thêm không cần thiết. Nếu hai người đồng ý về dữ liệu nhưng khác quan điểm về thị trường mục tiêu, thêm vài cuộc phỏng vấn có thể không giải quyết được lựa chọn chiến lược. Ngược lại, nếu họ tranh luận vì chỉ số dùng hai mẫu số khác nhau, cần sửa cách đọc dữ liệu trước khi chốt.

Không yêu cầu cả nhóm phải tin tưởng ở cùng một mức. Có thể chốt một bước đầu tư nhỏ, có thể đảo ngược, trong khi ghi lại ý kiến phản biện và điều kiện khiến ý kiến đó trở nên quyết định. Người có chức vụ cao không làm bằng chứng mạnh hơn; họ có thể quyết định chấp nhận rủi ro kinh doanh, nhưng cần nói rõ đây là lựa chọn chịu rủi ro chứ không phải kết quả nghiên cứu đã đổi.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| Chỉ báo cáo số lượt nhấp, không nối với hành vi có giá trị | Tối ưu được sự tò mò nhưng chưa biết công việc của người dùng có tốt hơn không | Nêu rõ lượt nhấp kiểm chứng giả thuyết nào và chưa trả lời điều gì |
| Đổi tiêu chí sau khi xem kết quả | Mọi kết quả đều có thể bị kể thành thành công | Giữ kết luận theo tiêu chí cũ; ghi giả thuyết và tiêu chí mới cho lần sau |
| Lấy phản hồi tích cực để bỏ qua hành vi không quay lại | Lời khen có thể không phản ánh ưu tiên thật | Phân tích khoảng cách giữa ý định và sử dụng trong bối cảnh thực |
| Cộng các nguồn không cùng mẫu số | Tạo tỷ lệ không có ý nghĩa hoặc đếm trùng | Ghi riêng đơn vị, mẫu số và sự trùng lặp giữa các nguồn |
| Chỉ nhìn kết quả gộp | Che khuất một nhóm được lợi và một nhóm chịu khó khăn | Phân tích nhóm có lý do, nhưng coi phát hiện sau thử nghiệm là giả thuyết cần xác nhận |
| Coi không có báo cáo sự cố là không có rủi ro | Có thể chưa có cơ chế phát hiện hoặc thời gian phơi nhiễm đủ | Ghi phạm vi kiểm tra, kênh phát hiện và giới hạn kết luận |
| Tiếp tục vì đã xây gần xong | Chi phí quá khứ lấn át giá trị tương lai | So khoản đầu tư sắp tới với phương án thay thế |
| Điều chỉnh nhiều thứ một lúc mà không nêu mục tiêu | Khó biết thay đổi nào ảnh hưởng đến kết quả | Chọn giả thuyết trọng tâm; nếu buộc đổi nhiều yếu tố, ghi giới hạn suy luận |
| Ghi “dừng” nhưng không thay đổi việc đang làm | Nguồn lực vẫn bị tiêu tốn | Gỡ cam kết liên quan và nêu điều kiện được mở lại |
| Chạy thêm thử nghiệm nhưng không có giới hạn | Khám phá kéo dài mà không làm quyết định tốt hơn | Đặt ngân sách học tập, người chốt và ngày xem xét |

## Bài thực hành

Các bài độc lập, dùng dữ kiện giả định của riêng từng bài; không cộng dồn mẫu giữa các bài. Làm bài trước khi mở đáp án gợi ý.

### Bài 1. Sửa câu kết luận

Viết lại ba câu sau thành ba kết luận phản ánh đúng giới hạn bằng chứng, mỗi câu kèm một điều chưa được chứng minh:

- “Người dùng thích nên chúng ta nên ra mắt cho tất cả khách hàng.”
- “Nhóm nhỏ đạt 83,3%, chứng tỏ toàn thị trường cửa hàng nhỏ đã được xác thực.”
- “Thử nghiệm không đạt nên vấn đề người dùng không tồn tại.”

Ở câu thứ hai, dữ kiện gốc là 5/6 cửa hàng nhỏ đạt trong một mẫu chạy thử được tuyển qua quan hệ sẵn có. Ở hai câu còn lại, không có bằng chứng bổ sung ngoài chính phát biểu đã cho.

### Bài 2. Kiểm tra điều kiện đồng thời

Một công cụ tổng hợp báo cáo được thử ở 10 nhóm làm việc. Tiêu chí đặt trước cho bước đầu tư tiếp theo là ít nhất 7/10 nhóm vừa dùng ở ít nhất ba tuần trong bốn tuần thử, vừa giảm ít nhất 15% thời gian làm báo cáo. Dữ liệu hợp lệ: 8 nhóm đạt điều kiện sử dụng, 7 nhóm đạt điều kiện thời gian, nhưng chỉ 6 nhóm đạt cả hai; kiểm tra bảo vệ không phát hiện vi phạm trong phạm vi đã theo dõi.

Đầu ra: tính tỷ lệ đạt đồng thời; kết luận theo ngưỡng gốc; chỉ ra một cách tính sai dễ khiến nhóm tuyên bố đạt; viết một câu nêu việc còn cần quyết định trước khi chọn điều chỉnh hay dừng. Không giả định có ngân sách kiểm chứng thêm khi đề chưa cấp.

### Bài 3. Xử lý phép đo hỏng

Một thử nghiệm hướng dẫn nhập môn có 12 người đủ điều kiện. Tiêu chí đã đặt là ít nhất 9/12 hoàn thành tác vụ trong ba ngày. Tám người có log đầy đủ đều hoàn thành; bốn người còn lại mất log do lỗi hệ thống và chưa xác định trạng thái hoàn thành. Kế hoạch chưa có quy tắc xử lý mất dữ liệu. Không được suy ra hành vi của bốn người này từ lời khen; nhóm chỉ còn hai ngày để kiểm tra khả năng phục hồi dữ liệu được phép sử dụng.

Đầu ra: nêu trạng thái kết luận hiện tại; tính cận thấp và cận cao của tỷ lệ hoàn thành; viết ba hành động theo thứ tự, có người chịu trách nhiệm và điểm dừng nếu sau hai ngày vẫn không phục hồi được. Phân biệt sửa phép đo với sửa sản phẩm.

### Bài 4. Chốt quyết định từ tình huống bàn giao ca

Chỉ dùng dữ kiện trong mục 6, viết một bản ghi không quá một trang, có đủ:

1. Kết luận theo tiêu chí ban đầu.
2. Quyết định bạn chọn và phạm vi áp dụng.
3. Hai bằng chứng mạnh nhất và hai giới hạn quan trọng nhất.
4. Một giả thuyết cần kiểm chứng tiếp.
5. Một việc không nên đưa vào phát triển ngay.
6. Điều kiện khiến bạn dừng hướng giải pháp hiện tại.

Trước khi xem gợi ý, tự kiểm tra: bạn có gọi 5/6 là bằng chứng xác nhận chắc chắn cho toàn bộ cửa hàng nhỏ không? Bạn có bỏ qua F vì F là cửa hàng nhỏ duy nhất không đạt không? Bạn có đánh đồng giảm thời gian trước–sau với tác động nhân quả đã chứng minh không?

## Câu hỏi tự kiểm tra

1. “Chưa đủ bằng chứng” khác quyết định “điều chỉnh” ở điểm nào?
2. Vì sao một lời hứa mua không trả lời cùng câu hỏi với một giao dịch mua thực tế?
3. Hai báo cáo cùng dựa trên một nhóm tham gia có trở thành hai nguồn xác nhận độc lập không? Vì sao?
4. Chỉ số chính vượt ngưỡng nhưng xảy ra vi phạm bảo vệ nghiêm trọng thì xử lý thế nào?
5. Vì sao “đã xây gần xong” chưa phải lý do đủ để đầu tư tiếp?
6. Một điều kiện xem xét lại tốt cần cụ thể hơn câu “khi có thêm dữ liệu” như thế nào?

## Đáp án gợi ý

<details>
<summary>Đáp án 4 bài thực hành</summary>

### Bài 1

- “Phản hồi tích cực cho thấy hướng giải pháp đáng xem xét, nhưng chưa đủ quyết định ra mắt rộng. Cần bằng chứng về hành vi có giá trị trong điều kiện sử dụng phù hợp.” Lời khen chưa chứng minh sử dụng lặp lại hoặc giá trị nhận được.
- “Trong 6 cửa hàng nhỏ của mẫu chạy thử, 5 cửa hàng đạt điều kiện. Đây là tín hiệu để đặt giả thuyết hẹp hơn, chưa phải ước lượng đáng tin cậy cho toàn phân khúc.” Mẫu nhỏ tuyển qua quan hệ sẵn có có thể khác thị trường mục tiêu.
- “Thử nghiệm hiện tại chưa đạt tiêu chí đã chọn. Cần xem lại tính hợp lệ và giả thuyết bị tác động trước khi kết luận về sự tồn tại của vấn đề.” Kết quả không đạt có thể do giải pháp hoặc cách kiểm chứng; riêng câu ban đầu chưa đủ để phân biệt.

### Bài 2

Tỷ lệ đạt đồng thời là 6/10 = 60%, thấp hơn 7/10 = 70%, nên chưa đạt tiêu chí tiếp tục cho phạm vi ban đầu. Không dùng 8/10, 7/10 hoặc trung bình hai tỷ lệ đó để thay cho phần giao của hai điều kiện: các nhóm đạt từng điều kiện không hoàn toàn trùng nhau.

Câu cần ghi tiếp: “Chưa mở rộng theo tiêu chí gốc; cần đánh giá nguyên nhân không đạt, cơ hội thay thế và ngân sách học thêm để chốt điều chỉnh một giả thuyết hay dừng hướng hiện tại.” Chưa có thông tin nguồn lực nên không được tự cam kết thêm một vòng thử hoặc kết luận vấn đề không tồn tại.

### Bài 3

Hiện **chưa kết luận được** việc đạt ngưỡng, vì bốn trạng thái bị thiếu do hệ thống đo. Cận thấp là 8/12 ≈ 66,7%; cận cao là 12/12 = 100%. Đây là khoảng kịch bản theo trạng thái còn thiếu, không phải khoảng tin cậy thống kê. Ngưỡng 9/12 nằm giữa hai cận nên dữ liệu hiện tại chưa xác định bên nào của ngưỡng.

1. Người phụ trách dữ liệu xác định lỗi, phạm vi mất log và khả năng phục hồi từ bản ghi được phép sử dụng; không gán bốn người là bỏ cuộc hoặc hoàn thành.
2. Trong tối đa hai ngày, người phụ trách dữ liệu khôi phục và đối soát sự kiện theo định nghĩa tác vụ, giữ dấu vết thay đổi; người nghiên cứu kiểm tra xem bối cảnh thực hiện có bị lỗi hệ thống tác động không.
3. Hết hạn, người phụ trách sản phẩm chốt hồ sơ. Nếu phục hồi đủ và phép kiểm chứng còn hợp lệ, áp lại ngưỡng 9/12 ban đầu; nếu không, ghi chưa kết luận, chưa dùng kết quả này để duyệt mở rộng. Chỉ đề xuất thử lại sau khi sửa phép đo và có ngân sách được duyệt riêng; nếu không có, dừng khoản kiểm chứng hiện tại.

Sửa đường ghi nhận là sửa cách kiểm chứng; chưa có căn cứ để yêu cầu thiết kế lại luồng hướng dẫn chỉ vì mất log. Phải đánh giá riêng nếu sự cố cũng cản trở người dùng làm tác vụ.

### Bài 4

Một đáp án hợp lý phải nói rõ phạm vi ban đầu **chưa đạt**: 5/8 thấp hơn 6/8. Có thể chọn điều chỉnh sang giả thuyết hẹp ở cửa hàng nhỏ, hoặc dừng nếu giới hạn nguồn lực của bối cảnh thực tế không cho phép kiểm chứng tiếp. Tuy nhiên, không thể kết luận “đã đạt phạm vi ban đầu” bằng cách đổi mẫu số sau khi biết kết quả.

Hai căn cứ nổi bật là mức đạt đồng thời 5/8 dưới ngưỡng và tín hiệu 5/6 ở nhóm nhỏ; ghi kèm bằng chứng phản bác F, G, H và việc 4/8 cửa hàng cần hỗ trợ cao. Hai giới hạn cần nêu là mẫu nhỏ chưa có cơ sở để suy rộng cho thị trường và thiết kế trước–sau chưa loại trừ yếu tố khác; mức hỗ trợ còn hạn chế khả năng suy rộng sang tự vận hành.

Giả thuyết tiếp theo có thể là: cửa hàng nhỏ với người phụ trách ca rõ ràng nhận được giá trị lặp lại từ phiếu mà không cần hỗ trợ hằng ngày. Phải kiểm chứng cả phần giá trị lẫn mức hỗ trợ, thay vì chỉ làm giao diện dễ nhìn hơn.

Việc chưa nên làm ngay là mở rộng hỗ trợ nhiều vai trò cho mọi chuỗi cửa hàng. Một điều kiện dừng có thể là không giữ được hành vi sử dụng và lợi ích công việc khi giảm hỗ trợ xuống mức nhóm có khả năng cung cấp. Ngưỡng cụ thể cần được thống nhất trước lần thử mới, phù hợp quyết định và nguồn lực của nhóm. Bản ghi cần chỉ định người phụ trách sản phẩm chốt quyết định và giới hạn chuẩn bị tối đa hai tuần như hồ sơ mẫu, không tự gia hạn.

</details>

<details>
<summary>Đáp án 6 câu hỏi tự kiểm tra</summary>

1. “Chưa đủ bằng chứng” chỉ nói mức hiểu biết hiện tại. “Điều chỉnh” phải nói thay giả thuyết, phân khúc, giải pháp hoặc phép kiểm chứng nào, ai thực hiện, trong giới hạn nào; nếu không, chưa có lựa chọn hành động.
2. Lời hứa phản ánh ý định trong bối cảnh hỏi; giao dịch phản ánh hành vi có đánh đổi thực. Cả hai đều cần bối cảnh nhưng không thay thế nhau khi đánh giá hành vi trả tiền.
3. Không. Cùng người tham gia tạo sự phụ thuộc và có thể lặp lại một quan sát; cần ghi nguồn gốc thay vì tăng số nguồn xác nhận một cách hình thức.
4. Tạm dừng hoạt động liên quan, bảo vệ người dùng và xử lý sự cố; chỉ xem xét thử lại sau khắc phục và đánh giá rủi ro. Điểm giá trị cao không bù được vi phạm nghiêm trọng.
5. Phần đã chi là chi phí quá khứ. Quyết định tiếp theo phải so giá trị, chi phí và rủi ro từ hiện tại với phương án thay thế; phần đã xây chỉ có ý nghĩa nếu thực sự giảm chi phí tương lai.
6. Phải ghi bằng chứng hoặc sự kiện nào có thể đổi lựa chọn, ai xem xét và khi nào. Ví dụ: đến hạn hai tuần, nếu chưa có kế hoạch kiểm chứng khả thi thì dừng khoản chuẩn bị; “có thêm dữ liệu” không cho biết cần học gì hoặc có được kéo dài không.

</details>

## Checklist nghiệm thu quyết định

- [ ] Câu hỏi quyết định ghi rõ đối tượng, vấn đề, giải pháp và khoản đầu tư sắp tới.
- [ ] Mỗi giả thuyết quan trọng có quan sát nguồn gốc, phương pháp, thời gian và giới hạn bằng chứng.
- [ ] Tử số, mẫu số, đơn vị đo và điều kiện đạt đồng thời giữ đúng thiết kế; không đếm thao tác thành người hoặc cửa hàng độc lập.
- [ ] Đã kiểm tra tuyển mẫu, chất lượng ghi nhận, dữ liệu thiếu và mức hỗ trợ; phần chưa đủ hợp lệ được ghi là chưa kết luận.
- [ ] Tiêu chí đặt trước tách khỏi giả thuyết sinh ra sau khi thấy kết quả; không sửa ngưỡng để tuyên bố đạt.
- [ ] Giới hạn bảo vệ có cách phát hiện và nhánh tạm dừng khi vi phạm; không lấy chỉ số chính để bù trừ.
- [ ] Bằng chứng phản bác và khác biệt phân khúc còn trong bản tổng hợp, kèm giới hạn của mẫu nhỏ và suy luận nhân quả.
- [ ] Đã chọn tiếp tục, điều chỉnh hoặc dừng cho phạm vi cụ thể, so với ít nhất một lựa chọn thay thế và chi phí tương lai.
- [ ] Mọi việc làm tiếp có người phụ trách, thời hạn, trần nguồn lực và điều kiện xem xét lại; không tự gia hạn khám phá.
- [ ] Lộ trình và danh sách ưu tiên đã phản ánh việc bỏ, hoãn hoặc làm tiếp; bằng chứng được lưu đúng quyền truy cập.

## Kết luận

Tổng hợp kết quả khám phá là công việc ra quyết định dưới bất định, không phải cuộc thi tìm nhiều bằng chứng thuận chiều nhất. Một kết luận tốt nối được chuỗi:

```text
Quyết định cần đưa ra
→ Giả thuyết quan trọng
→ Bằng chứng phù hợp và giới hạn
→ Đối chiếu tiêu chí
→ Tiếp tục / điều chỉnh / dừng với phạm vi rõ ràng
→ Hành động, người chịu trách nhiệm và điều kiện xem xét lại
```

Tiếp tục đúng nghĩa là mua thêm một mức cam kết mà bằng chứng hiện có đủ sức hỗ trợ. Điều chỉnh đúng nghĩa là nói rõ điều gì thay đổi và vì sao cần kiểm chứng lại. Dừng đúng nghĩa là giải phóng nguồn lực mà vẫn giữ lại bài học có thể sử dụng về sau.

## Tài liệu tham khảo

- [GOV.UK Service Manual: Analyse a research session](https://www.gov.uk/service-manual/user-research/analyse-a-research-session)
  Hướng dẫn tách quan sát khỏi diễn giải, nhóm phát hiện và chuyển kết quả nghiên cứu thành hành động sản phẩm.
- [Strategyzer: Capture customer insights and actions with the Learning Card](https://www.strategyzer.com/library/capture-customer-insights-and-actions-with-the-learning-card)
  Tra cứu cách nối giả thuyết đã thử, quan sát, điều rút ra và hành động; phù hợp để thiết kế bản ghi học tập sau thử nghiệm.
- [Microsoft Research: Three Key Checklists and Remedies for Trustworthy Analysis of Online Controlled Experiments at Scale](https://www.microsoft.com/en-us/research/publication/three-key-checklists-and-remedies-for-trustworthy-analysis-of-online-controlled-experiments-at-scale/)
  Tra cứu rủi ro mất dữ liệu, kiểm tra thiếu và thiết kế sai khi phân tích thử nghiệm có đối chứng; không dùng tài liệu này để gán tính nhân quả cho ví dụ trước–sau của bài.
