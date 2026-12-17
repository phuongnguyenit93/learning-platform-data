# Quản lý thay đổi phạm vi và ghi nhận quyết định đánh đổi

> **Trọng tâm bài học:** Đánh giá thay đổi phạm vi theo kết quả người dùng, ràng buộc và công việc phải đánh đổi, thay vì nhận thêm từng tính năng riêng lẻ. **Nguyên tắc cốt lõi:** Mỗi thay đổi quan trọng phải có người quyết định đúng thẩm quyền, lý do có thể truy vết và điều kiện xem xét lại; tiếp nhận yêu cầu chưa có nghĩa là cam kết thực hiện.

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt thay đổi phạm vi với việc làm rõ yêu cầu, sửa lỗi và học thêm từ người dùng.
- Đánh giá một yêu cầu thay đổi dựa trên kết quả sản phẩm, năng lực thực hiện, rủi ro và những việc phải bỏ đi.
- Tổ chức quyết định đúng cấp mà không biến mọi điều chỉnh backlog thành một thủ tục phê duyệt nặng nề.
- Ghi lại lý do lựa chọn, hệ quả đã chấp nhận và điều kiện xem xét lại để nhóm có thể tiếp tục học hỏi.

Trong quản lý sản phẩm, backlog chuyển vấn đề và giả thuyết thành công việc có thể thực hiện. Khi có bằng chứng mới, backlog cần thay đổi. Vấn đề không phải là ngăn mọi thay đổi, mà là làm cho sự thay đổi có chủ đích: nhóm biết mình đang bảo vệ kết quả nào, đổi điều gì và chịu trách nhiệm ra sao.

## 1. Phạm vi là một thỏa thuận về ranh giới

**Phạm vi sản phẩm** mô tả những vấn đề, nhóm người dùng, hành trình và khả năng mà sản phẩm sẽ phục vụ. **Phạm vi của một lần phát hành** là phần nhóm dự kiến đưa ra trong một khoảng thời gian cụ thể. Một khả năng có thể thuộc định hướng dài hạn nhưng chưa thuộc lần phát hành hiện tại.

Một thỏa thuận phạm vi hữu ích thường gồm:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Kết quả mong muốn | Hành vi hoặc kết quả của người dùng cần thay đổi thế nào? |
| Đối tượng và tình huống | Phục vụ ai, ở bước nào của hành trình, với giới hạn nào? |
| Trong phạm vi | Các khả năng và luồng nào cần có để tạo ra giá trị? |
| Ngoài phạm vi | Những khả năng liên quan nào chủ động chưa làm? |
| Điều kiện chấp nhận | Dựa vào đâu để xác nhận giải pháp đáp ứng yêu cầu? |
| Ràng buộc | Thời điểm, năng lực, chi phí, phụ thuộc và các nghĩa vụ bắt buộc là gì? |
| Giả định | Điều gì đang được tin là đúng nhưng chưa được kiểm chứng đủ? |

Đường cơ sở phạm vi là ảnh chụp thỏa thuận tại một thời điểm, không phải lời khẳng định rằng nhóm sẽ không học thêm. Nó cho phép so sánh trước và sau, đồng thời giúp phát hiện một yêu cầu tưởng nhỏ nhưng thực ra thay đổi mục tiêu.

Ví dụ giả định: một công cụ đặt lịch muốn giúp cửa hàng mới tự tạo và công bố lịch đầu tiên. Lần phát hành có thể chỉ hỗ trợ một chi nhánh, một múi giờ và một người quản trị. Quản lý chuỗi cửa hàng, phân quyền nhiều cấp và đồng bộ hai chiều với hệ thống khác đều có thể cần trong tương lai, nhưng phải được nêu rõ là ngoài phạm vi hiện tại.

Câu “làm tính năng đặt lịch” quá rộng để quản lý thay đổi. Câu “giúp quản trị viên của một cửa hàng công bố lịch đầu tiên, chưa hỗ trợ nhiều chi nhánh” tạo được ranh giới để thảo luận.

## 2. Nhận diện đúng loại thay đổi

Không phải mọi chỉnh sửa mô tả backlog đều là tăng phạm vi. Cũng không phải mọi việc được gọi là “sửa nhỏ” đều nhỏ.

| Loại việc | Ví dụ giả định | Cách xử lý ban đầu |
|---|---|---|
| Làm rõ yêu cầu | Bổ sung ví dụ cho quy tắc đã được thống nhất | Cập nhật mô tả, kiểm tra tác động; không mặc định cần phê duyệt cấp cao |
| Sửa lỗi so với thỏa thuận | Hệ thống vẫn cho đặt lịch trùng dù tiêu chí chấp nhận đã cấm | Theo quy trình lỗi; cập nhật dự báo nếu sửa lỗi chiếm năng lực đáng kể |
| Phát hiện yêu cầu còn thiếu | Luồng tạo lịch không xử lý thời điểm kết thúc trước thời điểm bắt đầu | Xem xét mức cần thiết để đạt kết quả và chất lượng đã cam kết; minh bạch công việc mới phát hiện |
| Mở rộng phạm vi | Từ một chi nhánh sang nhiều chi nhánh | Phân tích lại đối tượng, luồng, dữ liệu, kiểm thử và vận hành |
| Thay cách giải quyết | Bỏ trình nhập dữ liệu phức tạp, dùng mẫu nhập đơn giản | Đánh giá lại hiệu quả và tác động; phạm vi công việc có thể giảm nhưng vẫn cần ghi nhận quyết định quan trọng |
| Đổi mục tiêu hoặc cam kết | Từ thử nghiệm nội bộ sang ra mắt cho mọi khách hàng | Đưa lên đúng cấp quyết định vì điều kiện thành công và mức rủi ro đã thay đổi |

Việc phân loại dựa trên nội dung thỏa thuận và tác động thực tế, không dựa trên người yêu cầu. Một đề xuất của lãnh đạo vẫn cần làm rõ vấn đề; một phát hiện từ kỹ sư vẫn có thể là thay đổi sản phẩm lớn.

Nếu một yêu cầu bắt buộc đã bị bỏ sót, không nên đổi tên nó thành “ngoài phạm vi” chỉ để giữ nguyên báo cáo tiến độ. Nhóm phải phản ánh trung thực công việc cần có, cập nhật kế hoạch và xử lý nguyên nhân bỏ sót.

### Dấu hiệu phạm vi đang tăng mà chưa được quyết định

- Tiêu chí chấp nhận được thêm liên tục sau khi công việc đã bắt đầu.
- Một trường nhập liệu kéo theo phân quyền, xuất dữ liệu, thông báo và báo cáo nhưng chỉ phần giao diện được ước lượng.
- Nhóm đồng ý thêm từng yêu cầu nhỏ, song không cập nhật tổng năng lực còn lại.
- Bản demo tạo kỳ vọng cho khách hàng khác với thỏa thuận phát hành.
- Câu “tiện làm luôn” thay thế cho phân tích giá trị và chi phí cơ hội.
- Những việc chưa quyết định xuất hiện trong thông điệp ra mắt như thể đã được cam kết.

## 3. Bảo vệ kết quả và ràng buộc, không bảo vệ danh sách tính năng bằng mọi giá

Khi có đề xuất mới, hãy quay lại vấn đề người dùng và giả thuyết sản phẩm. Đề xuất đó có làm tăng khả năng đạt kết quả hay chỉ làm giải pháp trông đầy đủ hơn?

Ví dụ, nếu giả thuyết là “cửa hàng chưa công bố lịch vì phải nhập quá nhiều dữ liệu ban đầu”, nhập dữ liệu hàng loạt có thể liên quan trực tiếp. Nếu đề xuất là thay hiệu ứng chuyển màn hình, mối liên hệ với kết quả cần được giải thích và kiểm chứng riêng.

Mỗi lần phát hành nên xác định điều nào là ràng buộc cứng, điều nào có thể thương lượng:

- **Thời điểm cố định:** ưu tiên thay đổi phạm vi, cách chia lát cắt hoặc nhóm người dùng được phục vụ trước.
- **Khả năng bắt buộc phải đủ:** có thể cần điều chỉnh thời điểm hoặc tăng năng lực sau khi kiểm tra tính khả thi.
- **Ngân sách hoặc năng lực cố định:** lựa chọn ít việc hơn, giải pháp đơn giản hơn hoặc giảm số việc làm đồng thời.
- **Mức chất lượng và nghĩa vụ bắt buộc:** không âm thầm hạ yêu cầu an toàn, bảo vệ dữ liệu, tính đúng đắn hoặc nghĩa vụ áp dụng để bù cho việc thêm tính năng.

Không thể mặc định giữ nguyên đồng thời mọi yêu cầu, mọi mốc thời gian và mọi giới hạn nguồn lực khi lượng việc tăng. Thêm người cũng không chuyển ngay thành năng lực hữu dụng: còn thời gian tiếp nhận, phối hợp, chia việc và phụ thuộc chuyên môn.

Phân biệt **giảm phạm vi** với **cắt chất lượng của phạm vi còn lại**. Chưa cung cấp báo cáo nâng cao là một lựa chọn phạm vi. Cung cấp báo cáo nhưng biết số liệu sai mà không xử lý hoặc giới hạn sử dụng phù hợp là một vấn đề khác.

## 4. Thiết lập quyền quyết định trước khi xảy ra tranh luận

Nhóm nên thống nhất quyền hạn theo mức ảnh hưởng. Không có một sơ đồ phê duyệt duy nhất phù hợp cho mọi tổ chức, nhưng trách nhiệm cần rõ ở các vai trò sau:

| Vai trò | Đóng góp chính |
|---|---|
| Người đề xuất | Nêu vấn đề, bằng chứng, mức khẩn cấp và hệ quả nếu không thay đổi |
| Người quản lý sản phẩm | Liên kết với mục tiêu, đề xuất ưu tiên và phương án đánh đổi trong quyền hạn được giao |
| Thiết kế và nghiên cứu | Phân tích trải nghiệm, tính dễ dùng, nhu cầu và khả năng chia nhỏ giải pháp |
| Kỹ thuật và kiểm thử | Đánh giá tính khả thi, mức bất định, phụ thuộc, kiểm thử, triển khai và vận hành |
| Chủ sở hữu chuyên môn liên quan | Xác định các điều kiện bắt buộc về dữ liệu, an toàn, khả năng tiếp cận hoặc nghĩa vụ khác khi cần |
| Người có quyền cam kết | Quyết định thay đổi vượt quyền của nhóm, như đổi mốc đã cam kết hoặc phân bổ lại ngân sách |

Một người chịu trách nhiệm quyết định không có nghĩa là người đó tự tạo ra bằng chứng hoặc tự ước lượng mọi tác động. Người quyết định cần nhận đầu vào từ những người hiểu công việc và chịu hệ quả.

Có thể dùng ba mức xử lý:

1. **Điều chỉnh trong quyền tự chủ của nhóm:** không đổi mục tiêu, cam kết, mức rủi ro hay ràng buộc; nhóm cập nhật backlog và ghi nhận vừa đủ.
2. **Thay đổi ảnh hưởng kế hoạch phát hành:** cần xem lại công việc đang làm, các bên phụ thuộc và thông điệp ra mắt; quyết định có ghi nhận rõ.
3. **Thay đổi vượt thẩm quyền hoặc ngưỡng rủi ro:** người có quyền cam kết và chủ sở hữu chuyên môn liên quan cùng xử lý trước khi thực hiện.

Ngưỡng có thể dựa trên ảnh hưởng tới người dùng, ngân sách, mốc cam kết, dữ liệu hoặc phụ thuộc liên nhóm, không chỉ dựa trên số ngày công. Một thay đổi ít công sức vẫn có thể tạo hệ quả lớn.

Nếu nhóm vận hành theo Scrum, công việc trong Sprint có thể được làm rõ và thương lượng lại cùng Product Owner khi học thêm, nhưng không được làm nguy hại Sprint Goal. Backlog phát hành và Sprint Backlog không phải cùng một đối tượng; thêm ý tưởng vào Product Backlog không đồng nghĩa đã nhận làm trong Sprint hiện tại.

## 5. Quy trình xử lý một đề xuất thay đổi

Sơ đồ dưới đây tóm tắt đường xử lý thông thường. Nhánh thiếu bằng chứng quay lại phân tích; nhánh vượt quyền cần quyết định ở cấp phù hợp, không được coi sự im lặng là chấp thuận.

```mermaid
flowchart TD
    A["Tiếp nhận và tách vấn đề khỏi giải pháp"] --> B["Phân loại so với đường cơ sở phạm vi"]
    B --> C["Phân tích giá trị, năng lực, rủi ro và chi phí cơ hội"]
    C --> D{"Đủ bằng chứng để quyết định?"}
    D -->|Chưa| E["Giao người kiểm chứng và hẹn điểm quay lại"]
    E --> C
    D -->|Đủ| F{"Trong thẩm quyền của nhóm?"}
    F -->|Không| G["Chuyển người có quyền cam kết và chuyên môn liên quan"]
    F -->|Có| H["Chọn phương án và ghi nhận đánh đổi"]
    G --> H
    H --> I["Cập nhật backlog, tiêu chí và kế hoạch liên quan"]
    I --> J["Theo dõi hệ quả và tín hiệu xem xét lại"]
    J -->|Giả định thay đổi| C
```

### Bước 1: Ghi nhận yêu cầu mà chưa biến nó thành cam kết

Ghi ngắn gọn:

- Ai đang gặp vấn đề, trong tình huống nào?
- Bằng chứng đến từ đâu và còn giới hạn gì?
- Người đề xuất muốn đạt kết quả nào?
- Vì sao cần quyết định lúc này? Mốc đó là ràng buộc thật hay mong muốn?
- Nếu chưa làm, thiệt hại hoặc cơ hội bỏ lỡ là gì?

Giữ riêng **vấn đề** và **giải pháp được đề xuất**. “Cần nhập tệp CSV” là một giải pháp. “Cửa hàng có sẵn danh sách dịch vụ nhưng phải nhập lại từng dòng” là vấn đề có thể dẫn tới nhiều cách giải quyết.

Trạng thái “đã tiếp nhận” chỉ xác nhận yêu cầu đã được ghi nhận. Nó không có nghĩa là đã được ưu tiên, ước lượng đầy đủ hoặc hứa ngày giao.

### Bước 2: Kiểm tra mức độ cần thiết và bằng chứng

So với kết quả phát hành, đề xuất này:

- Là điều kiện cần để người dùng hoàn thành hành trình cốt lõi?
- Là cách tăng giá trị nhưng vẫn có thể để sau?
- Là yêu cầu của một phân khúc chưa thuộc lần phát hành?
- Là phản ứng trước một trường hợp riêng chưa đủ để khái quát?
- Là phát hiện khiến giả thuyết hoặc kế hoạch cũ không còn hợp lý?

Không bỏ qua bằng chứng mới chỉ vì đã chốt phạm vi. Ngược lại, một ý kiến mạnh hoặc một khách hàng lớn không tự động chứng minh rằng giải pháp cần được làm ngay cho mọi người dùng.

### Bước 3: Phân tích tác động toàn hành trình

Ước lượng phần thay đổi trực tiếp và công việc kéo theo:

| Nhóm tác động | Câu hỏi phân tích |
|---|---|
| Giá trị và học hỏi | Phục vụ bao nhiêu người dùng mục tiêu? Kiểm chứng giả thuyết nào? Còn giả định quan trọng nào? |
| Trải nghiệm | Người dùng bắt đầu, hoàn tất, sửa sai và nhận hỗ trợ ra sao? |
| Thực hiện | Thiết kế, phát triển, kiểm thử, nội dung, dữ liệu và phát hành cần thêm gì? |
| Phụ thuộc | Có cần thay đổi từ nhóm khác, nhà cung cấp hoặc hệ thống chưa sẵn sàng không? |
| Chất lượng và rủi ro | Có làm thay đổi phân quyền, dữ liệu nhạy cảm, độ tin cậy hay điều kiện bắt buộc không? |
| Vận hành và ra mắt | Hỗ trợ, tài liệu, hướng dẫn, thông báo và theo dõi sau phát hành cần thay đổi thế nào? |
| Chi phí cơ hội | Việc nào bị chậm hoặc bỏ nếu nhận yêu cầu này? Ai chịu ảnh hưởng? |
| Khả năng đảo ngược | Có thể thử trên nhóm nhỏ, tắt lại hoặc rút lui mà không gây hại đáng kể không? |

Nêu khoảng ước lượng và mức tin cậy khi thông tin còn ít. Tách **ngày công** khỏi **thời gian lịch**: công việc sáu ngày công có thể kéo dài hơn nếu phải chờ phụ thuộc hoặc người có chuyên môn đặc thù.

Chi phí đã bỏ ra không phải lý do đủ để tiếp tục một phương án kém giá trị. Tuy nhiên, chi phí dừng, chuyển đổi, tháo dỡ hoặc di chuyển dữ liệu trong tương lai vẫn là tác động cần tính.

### Bước 4: So sánh ít nhất các lựa chọn thực sự khác nhau

Những phương án thường cần xem xét gồm:

- Giữ kế hoạch hiện tại và hoãn yêu cầu mới.
- Nhận yêu cầu mới nhưng bỏ hoặc giảm một phần phạm vi khác.
- Chia thành lát cắt nhỏ phục vụ một nhóm người dùng hoặc một tình huống trước.
- Thử nghiệm để giảm bất định rồi mới cam kết xây dựng rộng.
- Điều chỉnh mốc hoặc nguồn lực nếu người có quyền cam kết chấp thuận.
- Dừng hoặc thay hướng nếu bằng chứng đã làm mất cơ sở của kế hoạch cũ.

Một lát cắt nhỏ phải tạo ra kết quả sử dụng được, với giới hạn được thông báo rõ. Chỉ làm giao diện trong khi người dùng chưa hoàn tất được tác vụ không tự nhiên trở thành một phiên bản có giá trị.

Chấm điểm có thể hỗ trợ thảo luận, nhưng không làm mất đi ràng buộc cứng. Không dùng điểm giá trị cao để bù trừ một nghĩa vụ bắt buộc chưa được đáp ứng. Khi chưa đủ bằng chứng, ghi “chưa biết” và đề xuất cách kiểm chứng thay vì tạo một con số có vẻ chính xác.

### Bước 5: Quyết định và ghi nhận điều kiện đi kèm

Kết quả có thể là chấp nhận, chấp nhận có điều kiện, hoãn, từ chối hoặc cần thêm thông tin. Với mỗi kết quả, phải rõ:

- Ai là người có quyền quyết định?
- Phương án nào được chọn và vì sao?
- Phạm vi nào thêm, bỏ, giữ lại hoặc đổi thứ tự?
- Ràng buộc và hệ quả nào đã được chấp nhận?
- Điều kiện nào phải hoàn tất trước khi đưa vào thực hiện?
- Khi nào và dựa trên tín hiệu nào sẽ xem xét lại?

Quyết định “cần thêm thông tin” cũng cần người phụ trách, câu hỏi cần trả lời và thời điểm quay lại. Nếu không, yêu cầu sẽ nằm chờ vô thời hạn mà không ai biết nó còn quan trọng hay không.

### Bước 6: Đồng bộ các hiện vật bị ảnh hưởng

Một quyết định chỉ được thực thi trọn vẹn khi các nơi liên quan phản ánh cùng một trạng thái:

- Product Backlog: tách, gộp, đổi ưu tiên hoặc chuyển mục sang hoãn, kèm liên kết quyết định.
- Mô tả yêu cầu và tiêu chí chấp nhận: thể hiện chính xác phạm vi mới và giới hạn sử dụng.
- Kế hoạch phát hành, phụ thuộc và dự báo thời gian: phản ánh việc đã thêm hoặc bỏ.
- Thiết kế, kiểm thử, tài liệu, phân tích dữ liệu và vận hành: được cập nhật khi chịu ảnh hưởng.
- Thông điệp với người dùng, khách hàng hoặc nhóm nội bộ: không còn cam kết cũ mâu thuẫn.

Không cần chép toàn bộ quyết định vào mọi công cụ. Dùng một bản ghi làm nguồn tham chiếu, rồi liên kết từ các nơi có công việc liên quan. Với yêu cầu đã bị loại, giữ dấu vết và lý do thay vì xóa sạch khiến người khác đề xuất lại mà không có ngữ cảnh.

### Bước 7: Theo dõi hệ quả sau quyết định

Sau khi thực hiện, so sánh điều đã kỳ vọng với điều xảy ra: người dùng có hoàn tất tác vụ không, công sức có vượt dự báo không, phần bị hoãn có gây vấn đề không? Kết quả này giúp cải thiện các quyết định tiếp theo.

Không quy mọi biến động số liệu cho một thay đổi phạm vi. Ghi rõ nhóm người dùng được quan sát, khoảng quan sát, giới hạn dữ liệu và những thay đổi đồng thời có thể ảnh hưởng kết quả.

## 6. Ví dụ hoàn chỉnh: nhận yêu cầu nhập dữ liệu sát lần phát hành

Toàn bộ dữ kiện trong ví dụ này là giả định để luyện cách ra quyết định, không phải số liệu của một sản phẩm thực tế.

### Bối cảnh và kế hoạch ban đầu

Một nhóm đang chuẩn bị phát hành công cụ đặt lịch cho cửa hàng một chi nhánh. Kết quả mong muốn là giúp quản trị viên tự công bố lịch đầu tiên. Từ thời điểm ra quyết định đến mốc phát hành, nhóm dự báo có **20 ngày công kỹ thuật hữu dụng**, sau khi đã tính các công việc cố định khác.

Phạm vi dự kiến:

| Hạng mục | Công sức còn lại ước tính |
|---|---:|
| Hành trình đặt lịch cốt lõi và công việc kỹ thuật liên quan | 14 ngày công |
| Báo cáo nâng cao | 4 ngày công |
| Tổng công việc đã chọn | 18 ngày công |
| Năng lực dự phòng chưa phân bổ | 2 ngày công |

Ước lượng ở đây được đơn giản hóa để dễ tính. Trong thực tế, nhóm còn cần kiểm tra năng lực thiết kế, kiểm thử, hỗ trợ và phụ thuộc, thay vì chỉ cộng ngày công kỹ thuật.

Qua dùng thử, nhóm quan sát thấy một số cửa hàng có danh sách dịch vụ dài và phải nhập lại từng mục. Đề xuất mới là nhập dữ liệu từ tệp CSV. Đầu vào này có liên quan tới rào cản tạo lịch đầu tiên, nhưng nhóm chưa có đủ dữ liệu để khẳng định mức tăng tỷ lệ kích hoạt.

Sau khi phân tích, có hai cách làm:

- **Bản đầy đủ, 6 ngày công:** ánh xạ nhiều kiểu cột, xử lý nhiều định dạng và cung cấp màn hình sửa lỗi chi tiết.
- **Lát cắt giới hạn, 2 ngày công:** chỉ nhận một mẫu tệp cố định, có bước kiểm tra trước khi ghi dữ liệu, thông báo lỗi theo dòng và không nhập nếu tệp chưa hợp lệ. Chưa hỗ trợ ánh xạ cột tùy ý.

Nhóm cũng xác nhận có thể giảm báo cáo nâng cao 4 ngày công thành báo cáo cơ bản 2 ngày công mà không làm mất khả năng hoàn thành hành trình cốt lõi.

### Các phương án và phép tính

| Phương án | Phạm vi công việc sau thay đổi | Tổng ngày công | Phần còn lại trong năng lực 20 ngày công |
|---|---|---:|---:|
| A. Hoãn nhập tệp | 14 cốt lõi + 4 báo cáo nâng cao | 18 | 2 |
| B. Nhập theo mẫu, giảm báo cáo | 14 cốt lõi + 2 báo cáo cơ bản + 2 nhập tệp | 18 | 2 |
| C. Nhập đầy đủ, bỏ báo cáo | 14 cốt lõi + 6 nhập tệp | 20 | 0 |
| D. Thêm bản đầy đủ, giữ nguyên mọi việc | 14 cốt lõi + 4 báo cáo nâng cao + 6 nhập tệp | 24 | Thiếu 4 |

Phương án D vượt năng lực dự báo 4 ngày công. Nếu vẫn muốn giữ 2 ngày công dự phòng, phải giảm hoặc giải quyết thêm 6 ngày công so với lượng việc 24 ngày công. Hai phát biểu này khác nhau: một phát biểu so với toàn bộ năng lực, một phát biểu so với mức công việc cho phép khi giữ dự phòng.

Không được quy đổi ngay chênh lệch đó thành “trễ bốn ngày lịch”. Cần biết ai làm, việc nào có thể song song, phụ thuộc ở đâu và đường găng của kế hoạch là gì.

### Cách lựa chọn có căn cứ

Trong tình huống này, nhóm chọn **B**, với điều kiện kiểm tra mẫu tệp bằng dữ liệu dùng thử và xác nhận luồng xử lý lỗi trước khi bắt đầu xây dựng. Lý do:

1. Khả năng nhập theo mẫu giải quyết trực tiếp một rào cản đã quan sát của hành trình kích hoạt.
2. Báo cáo cơ bản giữ lại nhu cầu xem kết quả tối thiểu; phần báo cáo nâng cao có thể hoãn.
3. Tổng công việc vẫn là 18 ngày công, không mặc định tiêu hết phần dự phòng.
4. Bản giới hạn cho phép học về nhu cầu nhập tệp trước khi đầu tư vào khả năng ánh xạ linh hoạt.

Đây không phải phương án đúng trong mọi trường hợp. Nếu khách hàng mục tiêu không thể chuyển dữ liệu sang mẫu cố định, lát cắt hai ngày công có thể không đủ giá trị. Nếu báo cáo nâng cao là điều kiện bắt buộc đã cam kết với người dùng, nhóm không được tự bỏ nó chỉ để làm đẹp phép tính.

Giới hạn mẫu tệp, cách xử lý dữ liệu lỗi và phạm vi báo cáo phải đi vào tiêu chí chấp nhận. Những chữ như “bản đơn giản” hoặc “làm vừa đủ” không thay thế được các điều kiện cụ thể này.

### Sản phẩm đầu ra: lát cắt backlog và điều kiện chấp nhận

Trong ví dụ, nhóm cụ thể hóa phương án B thành ba mục: **BL-01** giữ hành trình cốt lõi 14 ngày công; **BL-02** giữ báo cáo cơ bản 2 ngày công, chuyển báo cáo nâng cao sang trạng thái hoãn; **BL-03** thêm nhập theo mẫu 2 ngày công có điều kiện. Cả ba mục tham chiếu quyết định **QD-017** ở mục 7. Các mã này chỉ là mã trong tình huống giả định, không phải liên kết tới hệ thống thật.

Mẫu CSV của BL-03 chỉ có ba cột `ten_dich_vu`, `thoi_luong_phut`, `gia_vnd`; tên không rỗng, thời lượng là số nguyên dương và giá là số nguyên không âm. Đây là quy tắc minh họa cần được thiết kế và kỹ thuật xác nhận trước khi coi ước lượng hai ngày công còn phù hợp.

| Mã | Given — điều kiện ban đầu | When — hành động | Then — kết quả kiểm chứng được |
|---|---|---|---|
| AC-01 | Quản trị viên đang ở cửa hàng một chi nhánh, tệp có ít nhất một dòng và đúng mẫu, mọi dòng hợp lệ | Kiểm tra rồi xác nhận nhập | Hiển thị số dòng hợp lệ trước xác nhận; sau xác nhận, các dịch vụ xuất hiện trong danh sách để tiếp tục công bố lịch |
| AC-02 | Tệp có một dòng thiếu tên hoặc có thời lượng không dương | Kiểm tra tệp | Chưa ghi bất kỳ dịch vụ nào; báo số dòng và quy tắc vi phạm để người dùng sửa tệp rồi kiểm tra lại |
| AC-03 | Tệp có tên cột khác mẫu hoặc không có dòng dịch vụ | Kiểm tra tệp | Từ chối nhập, nêu yêu cầu dùng mẫu cố định và có dữ liệu; không tự ánh xạ cột ngoài phạm vi |
| AC-04 | Tệp hợp lệ đã qua kiểm tra nhưng quản trị viên chưa xác nhận | Hủy thao tác | Không ghi dữ liệu; người dùng vẫn có thể quay lại nhập thủ công |

**Nhánh ngoại lệ đầu-cuối:** Tệp có 20 dòng, dòng 8 thiếu tên. Hệ thống báo lỗi dòng 8 và không nhập 19 dòng còn lại; quản trị viên sửa tệp, kiểm tra lại, xem đủ 20 dòng hợp lệ rồi xác nhận. Cách xử lý toàn bộ hoặc không nhập giúp người dùng không phải đoán phần nào đã được ghi; nếu người dùng mục tiêu cần nhập từng phần, đó là đề xuất thay đổi cần phân tích lại, không âm thầm thêm vào BL-03.

Đầu ra của quyết định không chỉ là “chọn B”: backlog có phạm vi rõ, kiểm thử có AC-01 đến AC-04, hướng dẫn dùng thử có mẫu tệp và giới hạn, kế hoạch phát hành ghi 18/20 ngày công. Sau đợt dùng thử 5 cửa hàng, người quản lý sản phẩm ghi khả năng hoàn tất công bố lịch và các trở ngại còn lại vào phần theo dõi QD-017; chưa có dữ liệu nên không điền sẵn kết quả thành công.

## 7. Ghi nhận quyết định đánh đổi

### Bản ghi quyết định dùng để làm gì?

Bản ghi quyết định lưu **điều nhóm biết và lý do lựa chọn ở thời điểm quyết định**. Nó giúp người mới hiểu ngữ cảnh, giúp nhóm tránh tranh luận lại từ đầu và cho phép xem xét lại khi giả định đổi khác.

Bản ghi không phải biên bản chép mọi câu nói, cũng không phải công cụ tìm người để quy lỗi. Một quyết định hợp lý với bằng chứng lúc đó vẫn có thể cho kết quả không như mong đợi. Ngược lại, một kết quả tốt tình cờ không chứng minh quy trình ra quyết định đã tốt.

Những quyết định nên ghi riêng thường có một hoặc nhiều dấu hiệu:

- Thay đổi cam kết, mốc hoặc ranh giới phục vụ người dùng.
- Loại bỏ một phương án có người đang kỳ vọng.
- Chấp nhận chi phí vận hành, nợ sản phẩm hoặc rủi ro đáng kể.
- Dựa vào một giả định quan trọng chưa chắc chắn.
- Khó đảo ngược hoặc ảnh hưởng nhiều nhóm.

Một điều chỉnh câu chữ không đổi ý nghĩa có thể chỉ cần lịch sử chỉnh sửa của yêu cầu. Mức độ ghi nhận cần tương xứng với hệ quả.

### Mẫu bản ghi có thể áp dụng

```text
Mã quyết định và tiêu đề:
Ngày quyết định:
Trạng thái: Đề xuất / Đã chấp thuận / Hoãn / Không chấp thuận / Đã được thay thế
Người có quyền quyết định:
Người đóng góp đầu vào:

Bối cảnh và kết quả cần bảo vệ:
Đường cơ sở phạm vi hoặc kế hoạch đang áp dụng:
Yêu cầu thay đổi và lý do cần quyết định lúc này:
Bằng chứng, giới hạn bằng chứng và giả định chính:
Các ràng buộc không được vi phạm:

Các phương án đã xét:
- Phương án 1: giá trị kỳ vọng, công sức, rủi ro, việc phải bỏ.
- Phương án 2: giá trị kỳ vọng, công sức, rủi ro, việc phải bỏ.
- Giữ nguyên hiện trạng: hệ quả nếu chưa thay đổi.

Quyết định và lý do lựa chọn:
Phạm vi thêm / bỏ / giữ lại:
Hệ quả tích cực và bất lợi đã chấp nhận:
Điều kiện phải hoàn tất trước khi thực hiện:
Người thực hiện, người theo dõi và việc cần cập nhật:

Tín hiệu hoặc thời điểm xem xét lại:
Liên kết tới bằng chứng, backlog, tiêu chí chấp nhận và kế hoạch:
Kết quả theo dõi sau quyết định:
Bản ghi thay thế hoặc quyết định bị thay thế, nếu có:
```

Không bắt buộc mọi bản ghi dài như nhau. Có thể rút gọn nếu vẫn hiểu được quyết định, lý do, người chịu trách nhiệm và điều kiện xem xét lại.

### Ví dụ bản ghi cho phương án B

| Trường | Nội dung giả định |
|---|---|
| Mã và tiêu đề | QD-017: nhập danh sách dịch vụ theo mẫu cho lần phát hành đầu |
| Ngày và đầu mối | 12/05/2026; Linh phụ trách sản phẩm, An phụ trách kỹ thuật, Mai phụ trách thiết kế; ngày và nhân vật đều giả định |
| Trạng thái | Đã chấp thuận có điều kiện |
| Người quyết định | Người quản lý sản phẩm, trong quyền điều chỉnh phạm vi đã được giao |
| Bối cảnh | Cửa hàng một chi nhánh cần tự công bố lịch đầu tiên; nhập lại dữ liệu là rào cản đã quan sát trong dùng thử |
| Bằng chứng và bất định | Có quan sát trực tiếp về việc nhập lặp; chưa có ước lượng đáng tin cậy về mức tăng kích hoạt |
| Phương án chọn | Thêm nhập theo mẫu cố định 2 ngày công; giảm báo cáo nâng cao 4 ngày công xuống báo cáo cơ bản 2 ngày công |
| Ràng buộc bảo vệ | Giữ mốc dự kiến, hành trình cốt lõi, kiểm tra dữ liệu trước khi ghi và 2 ngày công dự phòng |
| Phương án không chọn | Hoãn toàn bộ vì có thể bỏ lỡ rào cản kích hoạt; bản đầy đủ vì chi phí cao hơn trong khi nhu cầu ánh xạ linh hoạt chưa được kiểm chứng |
| Bất lợi chấp nhận | Người dùng phải chuẩn bị đúng mẫu; chưa có báo cáo nâng cao và nhập tệp linh hoạt |
| Điều kiện thực hiện | Thiết kế và kỹ thuật xác nhận cách báo lỗi, dữ liệu dùng thử và khả năng hoàn tất tác vụ với mẫu cố định |
| Người theo dõi | Người quản lý sản phẩm theo dõi kết quả người dùng; kỹ thuật theo dõi công sức và lỗi xử lý tệp |
| Điểm xem xét lại | Trước khi triển khai nếu dự báo thay đổi vượt 18 ngày công; sau đợt dùng thử có hỗ trợ gồm 5 cửa hàng mục tiêu; hoặc ngay khi phát hiện rủi ro dữ liệu nghiêm trọng |
| Cập nhật cần làm | Backlog, tiêu chí nhập tệp, phạm vi báo cáo, kịch bản kiểm thử, hướng dẫn dùng thử và kế hoạch phát hành |

Mốc 5 cửa hàng là một điểm kiểm tra định tính của ví dụ, không phải cỡ mẫu đủ để suy ra tỷ lệ thành công cho toàn thị trường. Ngày quyết định thực tế, danh tính người chịu trách nhiệm và liên kết phải được điền khi áp dụng; không dùng một bản ghi thiếu các trường này làm bằng chứng rằng đã có phê duyệt thật.

Khi có dữ liệu mới, bổ sung phần theo dõi hoặc tạo quyết định thay thế, không sửa lại lý do cũ như thể nhóm đã biết trước kết quả. Duy trì liên kết hai chiều giữa quyết định cũ và mới để có thể truy vết.

## 8. Truyền đạt sự đánh đổi sao cho có thể hành động

Một thông báo tốt cần trả lời bốn câu hỏi: đổi gì, vì sao, ảnh hưởng tới ai và tiếp theo làm gì. Tránh thông điệp chỉ nói “phạm vi đã được cập nhật”.

Ví dụ thông báo nội bộ cho tình huống giả định:

> Nhóm chọn hỗ trợ nhập danh sách dịch vụ theo mẫu cố định trong lần phát hành đầu, đồng thời chuyển phần báo cáo nâng cao sang xem xét sau. Quyết định nhằm giảm thao tác nhập lặp khi cửa hàng tạo lịch đầu tiên. Báo cáo cơ bản vẫn nằm trong phạm vi. Tổng công việc dự báo giữ ở 18 ngày công, còn 2 ngày công dự phòng. Trước khi xây dựng, thiết kế và kỹ thuật cần xác nhận luồng kiểm tra tệp và báo lỗi. Những nơi đang giới thiệu báo cáo nâng cao cần cập nhật theo quyết định QD-017.

Với người dùng hoặc khách hàng, thông điệp cần tập trung vào khả năng họ có thể dùng, giới hạn và lựa chọn thay thế. Không công bố ngày giao chưa được người có thẩm quyền xác nhận. Không dùng bản ghi nội bộ có thông tin khách hàng, chi phí hoặc đánh giá nhạy cảm làm tài liệu chia sẻ công khai.

Nếu có bất đồng, ghi lại mối lo và bằng chứng còn thiếu. Người quyết định vẫn cần đưa ra lựa chọn trong quyền hạn; đồng thuận tuyệt đối không phải điều kiện cho mọi thay đổi. Với ràng buộc bắt buộc chưa được giải quyết, chuyển tới đúng người phụ trách thay vì coi sự im lặng là chấp thuận.

## 9. Xử lý thay đổi khẩn cấp mà vẫn giữ dấu vết

Lỗi nghiêm trọng hoặc rủi ro dữ liệu có thể cần phản ứng nhanh hơn quy trình thông thường. Nhóm nên có sẵn đường xử lý khẩn cấp với người trực trách nhiệm, phạm vi quyền hạn và điều kiện kích hoạt.

Trong tình huống khẩn cấp:

1. Xác định tác động và ưu tiên biện pháp giảm hại trong thẩm quyền, chẳng hạn dừng triển khai hoặc tạm giới hạn một khả năng.
2. Ghi tối thiểu vấn đề, người quyết định, hành động, thời điểm và lý do.
3. Thông báo cho những người đang phụ thuộc vào kế hoạch bị thay đổi.
4. Bổ sung phân tích, liên kết công việc và xem xét hệ quả khi tình hình ổn định.

“Khẩn cấp” không xóa bỏ các nghĩa vụ bắt buộc, quyền quyết định hoặc nhu cầu thông báo. Hạn chót do một người vừa nêu ra cũng không tự động biến yêu cầu đó thành sự cố cần chen ngang mọi công việc.

## Lỗi thường gặp và cách sửa

| Sai lầm | Vì sao gây hại | Cách sửa |
|---|---|---|
| Chỉ ghi việc thêm, không ghi việc bỏ | Mọi người tưởng kế hoạch cũ vẫn còn nguyên | Nêu rõ phạm vi thêm, bỏ, giữ và nhóm chịu ảnh hưởng |
| Chỉ hỏi “mất bao lâu?” | Bỏ qua giá trị, rủi ro và chi phí vận hành | Phân tích cả kết quả người dùng, phụ thuộc và hệ quả sau ra mắt |
| Lấy ước lượng ban đầu làm lời bảo đảm | Che khuất bất định và các phát hiện mới | Ghi khoảng, giả định và cập nhật dự báo khi có bằng chứng |
| Tiêu hết dự phòng để nhận thêm việc | Không còn khoảng xử lý bất định | Đưa việc dùng dự phòng thành một đánh đổi minh bạch |
| Ghi “đã thống nhất” nhưng không có người quyết định | Không rõ trách nhiệm hoặc thẩm quyền | Ghi người quyết định, trạng thái và điều kiện cụ thể |
| Chỉ ghi phương án thắng | Người sau không hiểu vì sao bỏ phương án khác | Giữ các lựa chọn chính, lý do không chọn và giới hạn bằng chứng |
| Chỉnh sửa lịch sử để khớp kết quả | Mất khả năng học từ giả định ban đầu | Giữ bản ghi gốc, bổ sung theo dõi hoặc bản ghi thay thế |
| Chuyển hết yêu cầu sang “để sau” | Backlog trở thành kho hứa ngầm | Phân biệt hoãn, không chấp thuận và cần thêm thông tin |
| Dùng quy trình như công cụ từ chối học hỏi | Nhóm bám kế hoạch dù vấn đề đã thay đổi | Quay lại kết quả, kiểm chứng giả thuyết và điều chỉnh có trách nhiệm |

Không đánh giá chất lượng quản lý thay đổi chỉ bằng số yêu cầu bị từ chối hoặc số lần thay phạm vi. Ít thay đổi có thể là ổn định, cũng có thể là không lắng nghe. Nhiều thay đổi có thể phản ánh học hỏi, nhưng cũng có thể cho thấy thỏa thuận ban đầu chưa rõ.

Những dấu hiệu hữu ích hơn gồm thời gian từ tiếp nhận tới quyết định, mức độ công việc chưa được quyết định lọt vào triển khai, các cam kết bị mâu thuẫn và những giả định lặp lại gây phát sinh. Dùng chúng để cải thiện cách làm, không để khuyến khích giấu yêu cầu hoặc chia nhỏ thay đổi nhằm né ngưỡng.

## Bài thực hành

Các tình huống dưới đây độc lập với nhau; số liệu đều giả định. Giải từng bài từ dữ kiện của chính bài đó, không cộng dồn năng lực hoặc thay đổi giữa các tình huống.

### Bài 1. Phân loại trước khi đưa vào kế hoạch

Đường cơ sở của công cụ đặt lịch ghi: một chi nhánh, một quản trị viên, không cho đặt lịch trùng. Có ba đầu vào mới: (a) thêm ví dụ minh họa hai lịch trùng nhau vào mô tả, không đổi quy tắc; (b) kiểm thử cho thấy vẫn đặt trùng được; (c) khách hàng muốn một tài khoản quản lý ba chi nhánh. Nhóm chỉ tự quyết điều chỉnh không đổi ranh giới hoặc cam kết phát hành.

**Đầu ra:** Lập bảng ba dòng, ghi loại việc, tác động cần kiểm tra và bước xử lý/đúng cấp quyết định. Viết một câu trả lời cho người yêu cầu (c) chỉ xác nhận tiếp nhận, không hứa ngày giao.

### Bài 2. Ra quyết định khi dự báo đổi khác

Một nhóm chuẩn bị phát hành công cụ đặt lịch cho cửa hàng một chi nhánh. Kế hoạch được chấp thuận có điều kiện trong QD-017 gồm 14 ngày công hành trình cốt lõi, 2 ngày công báo cáo cơ bản và 2 ngày công nhập tệp theo mẫu; năng lực còn lại là 20 ngày công, mong muốn giữ 2 ngày công dự phòng. QD-017 yêu cầu xem xét lại trước triển khai nếu tổng dự báo vượt 18 ngày công. Kỹ thuật nay phát hiện công sức nhập theo mẫu tăng từ **2 lên 4 ngày công** vì cần xử lý thêm các trường hợp dữ liệu. Các phần khác không đổi.

Hãy:

1. Tính tổng công việc mới và phần năng lực còn lại.
2. Xác định điều kiện xem xét lại nào đã được kích hoạt.
3. Đề xuất ít nhất ba lựa chọn, nêu điều mất đi ở mỗi lựa chọn.
4. Viết một đoạn cập nhật quyết định gồm lựa chọn, lý do, người cần tham gia và điều cần xác nhận.
5. Cho biết phải cập nhật những hiện vật nào nếu thay đổi được chấp thuận.

Không tự cắt kiểm tra dữ liệu bắt buộc để quay về ước lượng cũ. Bạn có thể đề xuất bỏ một khả năng, đổi cách giải quyết hoặc điều chỉnh kế hoạch, nhưng cần giải thích hệ quả.

### Bài 3. Xử lý ngoại lệ khẩn cấp và thẩm quyền

Trong đợt dùng thử công cụ đặt lịch, nhóm xác nhận bản xuất báo cáo chứa dữ liệu của cửa hàng khác. Quy trình nội bộ cho trưởng ca vận hành quyền tạm tắt chức năng xuất để giảm hại; việc mở lại phải có xác nhận của người phụ trách dữ liệu và kiểm thử. Người phụ trách bán hàng yêu cầu giữ chức năng vì có buổi demo. Kỹ thuật dự báo sửa và kiểm thử cần thêm 1 ngày công, trong khi lần phát hành còn 1 ngày công chưa phân bổ; chưa đánh giá ảnh hưởng tới lịch chung.

**Đầu ra:** Viết năm bước từ giảm hại tới xem xét mở lại; lập bản ghi khẩn cấp tối thiểu gồm người quyết định, lý do, trạng thái và đầu mối theo dõi. Nêu hai điều chưa thể kết luận chỉ từ “còn 1 ngày công” và ba hiện vật cần cập nhật. Không đưa dữ liệu bị lộ vào thông báo rộng rãi.

### Bài 4. Thiết kế một quyết định đánh đổi hoàn chỉnh

Ứng dụng học ngoại ngữ muốn người mới hoàn thành bài học đầu tiên. Nhóm còn năng lực 16 ngày công kỹ thuật, muốn giữ 2 ngày công dự phòng. Đường cơ sở gồm luồng cốt lõi 10 ngày công và lời nhắc học 4 ngày công. Qua sáu cuộc phỏng vấn người mới, bốn người gặp khó khi chọn bài; chưa có đo lường hành vi đủ để dự báo mức tăng hoàn tất. Đề xuất “bài học mẫu để bắt đầu ngay” cần 3 ngày công theo đánh giá hiện tại. Hai tính năng bổ sung đều không phải nghĩa vụ bắt buộc. Người quản lý sản phẩm được đổi phạm vi trong mức công việc tối đa 14 ngày công nếu vẫn bảo vệ hành trình cốt lõi; đổi mốc phải do người tài trợ quyết định. Nhóm tiếp thị đang có bản nháp giới thiệu lời nhắc, chưa công bố.

**Đầu ra:** So sánh tối thiểu ba phương án bằng phép tính; viết bản ghi QD-021 gồm bối cảnh/bằng chứng, người có quyền quyết định, lựa chọn/lý do, phạm vi thêm-bỏ-giữ, bất lợi, điều kiện và điểm xem xét lại. Gắn quyết định với các mục backlog và viết thông báo nội bộ 3–4 câu. Không tự khẳng định bốn trong sáu người đại diện cho toàn bộ thị trường.

### Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự giải</summary>

#### Bài 1

| Đầu vào | Phân loại | Tác động và bước tiếp theo |
|---|---|---|
| (a) Thêm ví dụ trùng lịch | Làm rõ yêu cầu | Đối chiếu ví dụ không đổi quy tắc; nhóm cập nhật mô tả và kiểm thử liên quan, không cần biến thành mở rộng phạm vi |
| (b) Vẫn đặt trùng được | Lỗi so với thỏa thuận | Xác định mức ảnh hưởng và công sức sửa; xử lý theo quy trình lỗi, cập nhật dự báo nếu chiếm năng lực đáng kể |
| (c) Quản lý ba chi nhánh | Mở rộng phạm vi | Phân tích phân quyền, dữ liệu, hành trình và công việc kéo theo; trình người có quyền đổi ranh giới/kế hoạch, chưa chen ngay vào lần phát hành |

Câu tiếp nhận có thể là: “Nhóm đã ghi nhận nhu cầu quản lý ba chi nhánh; cần đánh giá tác động và trao đổi với người có quyền quyết định trước khi xác nhận phạm vi hoặc thời điểm.” Cách nói này phân biệt nhận thông tin với nhận làm, tránh tạo một cam kết ngầm.

#### Bài 2

**Phép tính:** 14 + 2 + 4 = 20 ngày công. Nhóm vừa đủ năng lực danh nghĩa nhưng không còn dự phòng. So với mức 18 ngày công để giữ dự phòng, lượng việc vượt 2 ngày công.

**Điểm xem xét lại:** QD-017 đã quy định xem xét lại nếu tổng dự báo vượt 18 ngày công trước triển khai. Điều kiện đó đã xảy ra; không nên tiếp tục như thể quyết định cũ vẫn thỏa các điều kiện ban đầu.

**Các lựa chọn có thể phân tích:**

- Hoãn nhập tệp, giữ báo cáo cơ bản: tổng 16 ngày công, còn 4 ngày công chưa phân bổ; chấp nhận tiếp tục có thao tác nhập thủ công trong lần phát hành này.
- Giữ nhập theo mẫu, bỏ báo cáo cơ bản: tổng 18 ngày công, còn 2 ngày công; phải xác nhận báo cáo không phải điều kiện bắt buộc để hành trình sử dụng trọn vẹn hoặc để đáp ứng cam kết.
- Giữ cả nhập theo mẫu và báo cáo cơ bản: tổng 20 ngày công; người có quyền cần chấp nhận rõ việc không còn dự phòng và xem lại độ tin cậy của mốc phát hành.
- Điều chỉnh mốc hoặc nguồn lực: cần lập lại dự báo với phụ thuộc thực tế; không mặc định cứ tăng hai ngày lịch hoặc thêm một người là giải quyết được.

Không có một lựa chọn tối ưu duy nhất từ các con số trên. Cần kiểm tra giá trị của nhập tệp, nhu cầu báo cáo, cam kết và mức bất định còn lại. Một câu trả lời tốt nêu rõ điều chưa biết và người có thể xác nhận, thay vì dùng phép cộng để tự quyết thay mọi bên.

Đoạn cập nhật có thể theo cấu trúc: “Dự báo mới là 20 ngày công nên điều kiện giữ 2 ngày công dự phòng của QD-017 không còn đúng. Nhóm đề xuất xem xét bỏ báo cáo cơ bản để trở lại 18 ngày công, với điều kiện người quản lý sản phẩm và nhóm phụ trách khách hàng xác nhận không vi phạm nhu cầu cốt lõi hoặc cam kết đang áp dụng. Kỹ thuật xác nhận lại phạm vi nhập theo mẫu; nếu không đáp ứng điều kiện, đưa phương án hoãn nhập tệp hoặc đổi mốc tới người có quyền quyết định.” Đây là **đề xuất có điều kiện**, chưa phải một quyết định đã được chấp thuận.

Nếu được chấp thuận, cập nhật bản ghi quyết định hoặc tạo bản ghi thay thế, liên kết các mục backlog, thay tiêu chí chấp nhận chịu ảnh hưởng, kế hoạch phát hành, kiểm thử, tài liệu và thông điệp đã chia sẻ. Ghi cả lý do mới phát hiện để những lần ước lượng sau có đầu vào tốt hơn.

#### Bài 3

1. Trưởng ca vận hành kích hoạt quyền tạm tắt xuất báo cáo, ghi thời điểm và phạm vi chức năng bị hạn chế; giảm hại trước khi tranh luận tính năng demo.
2. Ghi nhận sự cố bằng mã SC-03, bằng chứng được lưu ở nơi hạn chế truy cập, người quyết định và lý do tắt; không đính dữ liệu cửa hàng vào thông báo chung.
3. Báo cho người phụ trách dữ liệu, sản phẩm, kỹ thuật, kiểm thử và đầu mối demo về trạng thái giới hạn; đầu mối có trách nhiệm xử lý thông báo cần thiết theo quy trình áp dụng. Yêu cầu của bán hàng không tự thay thế quyền xác nhận mở lại.
4. Kỹ thuật và kiểm thử xác nhận phạm vi sửa, phụ thuộc, dự báo; người quản lý sản phẩm phản ánh công việc phát sinh vào backlog và kế hoạch thay vì coi phần chưa phân bổ đã giải quyết hết sự cố.
5. Chỉ xem xét mở lại khi người phụ trách dữ liệu và kiểm thử xác nhận điều kiện; bổ sung bản ghi hệ quả và nguyên nhân sau khi ổn định.

**Bản ghi tối thiểu minh họa:** “SC-03, thời điểm T0 khi phát hiện trong ca trực; trưởng ca vận hành quyết định tạm tắt xuất báo cáo do đã xác nhận lẫn dữ liệu cửa hàng. Trạng thái: đã giới hạn chức năng, chưa được phép mở lại. Kỹ thuật phụ trách sửa, kiểm thử xác minh, người phụ trách dữ liệu cùng kiểm thử xác nhận mở lại; người quản lý sản phẩm cập nhật dự báo sau đánh giá.” T0 phải được thay bằng thời điểm thật khi vận hành; không có dữ kiện để ghi đã khắc phục.

Chưa thể kết luận (1) công việc sẽ xong sau một ngày lịch vì còn phân công và phụ thuộc; (2) mốc phát hành vẫn đáng tin cậy hoặc mở lại đã an toàn vì một ngày công chỉ là dự báo công sức. Cần cập nhật ít nhất bản ghi sự cố/quyết định, backlog và kiểm thử, kế hoạch phát hành cùng kịch bản demo. Không dùng phần dự phòng như lý do hạ điều kiện bảo vệ dữ liệu.

#### Bài 4

| Phương án | Phép tính ngày công | Dư so với năng lực 16 | Đánh đổi |
|---|---:|---:|---|
| A. Giữ lời nhắc, hoãn bài mẫu | 10 + 4 = 14 | 2 | Chưa xử lý bằng sản phẩm trở ngại chọn bài vừa quan sát |
| B. Bỏ lời nhắc, thêm bài mẫu | 10 + 3 = 13 | 3 | Chưa có khả năng nhắc quay lại học trong lần phát hành |
| C. Giữ cả hai | 10 + 4 + 3 = 17 | Thiếu 1 | Vượt năng lực 1 ngày công và vượt mức 14 để giữ dự phòng 3 ngày công |

**QD-021, bản đề xuất để người có quyền quyết định duyệt:**

- **Bối cảnh/bằng chứng:** Cần giúp người mới hoàn thành bài đầu; bốn trong sáu cuộc phỏng vấn nêu khó chọn bài, là tín hiệu định tính chứ chưa chứng minh tác động trên toàn bộ người dùng.
- **Người quyết định:** Người quản lý sản phẩm có quyền chọn B vì 13 không vượt 14 và vẫn giữ luồng cốt lõi; nếu muốn C, phải trao đổi người tài trợ về mốc/năng lực, không tự hứa giữ nguyên ngày giao.
- **Lựa chọn/lý do:** Đề xuất B để xử lý trở ngại gần với kết quả trước mắt. Chưa đủ dữ kiện loại trừ A trong mọi hoàn cảnh; cần kiểm tra xem bài mẫu có thật sự cho người mới bắt đầu dễ hơn không.
- **Thêm-bỏ-giữ:** Thêm BL-22 bài mẫu 3 ngày công, chuyển BL-23 lời nhắc sang hoãn, giữ BL-21 luồng cốt lõi 10 ngày công; mỗi mục tham chiếu QD-021. Tổng 13, còn 3 ngày công, trong đó bảo vệ 2 ngày công dự phòng, chưa tự phân bổ ngày còn lại.
- **Bất lợi chấp nhận:** Chưa kiểm chứng giá trị giữ chân của lời nhắc; người dùng chưa nhận được lời nhắc ở lần phát hành này. Ghi hoãn, không ghi đã hủy vĩnh viễn hay hứa lần phát hành kế tiếp.
- **Điều kiện:** Thiết kế xác nhận có đường bắt đầu bài mẫu và trở về lựa chọn bài; kỹ thuật/kiểm thử xác nhận phạm vi ba ngày công bao gồm xử lý lỗi cần thiết; nhóm tiếp thị thay bản nháp chưa công bố. Trạng thái vẫn là đề xuất cho tới khi người quản lý sản phẩm quyết định và ghi thời điểm.
- **Xem xét lại:** Trước triển khai nếu tổng dự báo vượt 14 hoặc bài mẫu không bảo vệ hành trình cốt lõi; sau đợt thử nội bộ một tuần được lên kế hoạch riêng, xem quan sát chọn bài, tỷ lệ hoàn tất bài đầu và lỗi. Ghi nhóm quan sát và giới hạn dữ liệu, không đặt sẵn một mức tăng chưa có bằng chứng.

Thông báo nội bộ khi đang xin quyết định có thể là: “Nhóm đề xuất thêm bài học mẫu và hoãn lời nhắc để tập trung vào bước hoàn thành bài đầu tiên. Tổng dự báo là 13/16 ngày công, vẫn giữ 2 ngày công dự phòng; tác động tới hoàn tất chưa được đo lường. Người quản lý sản phẩm cần quyết định sau xác nhận phạm vi với thiết kế, kỹ thuật và kiểm thử. Nếu chấp thuận QD-021, các đầu mối cập nhật BL-21 đến BL-23, tiêu chí chấp nhận, kế hoạch và bản nháp giới thiệu trước triển khai.” Cách diễn đạt giữ đúng trạng thái đề xuất, không giả lập một phê duyệt đã xảy ra.

</details>

## Câu hỏi tự kiểm tra

1. Đường cơ sở phạm vi khác lời hứa “không bao giờ thay đổi” ở điểm nào?
2. Vì sao thêm một ý tưởng vào Product Backlog không tự động thay đổi công việc Sprint hiện tại?
3. Một thay đổi chỉ tốn nửa ngày công có luôn thuộc quyền tự quyết của nhóm không? Vì sao?
4. Tại sao vẫn cần so sánh với phương án giữ nguyên hiện trạng và ghi cả phương án bị loại?
5. Điều gì xảy ra nếu bản ghi nói đã hoãn một tính năng nhưng tài liệu ra mắt vẫn nói sẽ có?
6. Khi xuất hiện bằng chứng trái giả định ban đầu, nên cập nhật lịch sử quyết định theo cách nào?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Đường cơ sở là thỏa thuận tại một thời điểm để so sánh trước-sau; có thể thay bằng quyết định có trách nhiệm khi học thêm. Đóng băng mọi thay đổi sẽ ngăn nhóm sửa giả định sai.
2. Product Backlog chứa công việc có thể được ưu tiên về sau; Sprint Backlog là kế hoạch hiện tại của Developers để đạt Sprint Goal. Phạm vi trong Sprint có thể được làm rõ và thương lượng với Product Owner khi học thêm, nhưng không làm nguy hại mục tiêu hay giảm chất lượng.
3. Không. Một thay đổi ít công sức vẫn có thể đổi quyền truy cập dữ liệu, vi phạm cam kết hoặc ảnh hưởng nhóm khác; thẩm quyền phải xét rủi ro và tác động, không chỉ số ngày công.
4. Giữ hiện trạng làm rõ hệ quả của việc chưa thay đổi, còn phương án bị loại cho thấy vì sao nhóm chọn cách hiện tại. Thiếu chúng dễ dẫn tới tranh luận lặp lại hoặc tưởng lựa chọn cũ vô căn cứ.
5. Nhóm đã tạo hai nguồn kỳ vọng mâu thuẫn, khiến người dùng hoặc nhóm phụ thuộc có thể hành động sai. Cần cập nhật thông điệp và kế hoạch liên quan theo bản ghi nguồn, xác nhận đầu mối đã xử lý chứ không chỉ gửi một đường dẫn.
6. Giữ lý do và bằng chứng gốc, bổ sung kết quả theo dõi hoặc tạo bản ghi mới thay thế với liên kết hai chiều. Cách này giúp phân biệt điều đã biết lúc quyết định với điều mới học, thay vì sửa lịch sử để có vẻ luôn đúng.

</details>

## Checklist nghiệm thu

- [ ] Ghi được kết quả, nhóm người dùng, trong/ngoài phạm vi và phiên bản đường cơ sở đang áp dụng.
- [ ] Phân loại yêu cầu bằng nội dung thỏa thuận, không mặc định mọi yêu cầu là tăng tính năng.
- [ ] Tách vấn đề, giải pháp đề xuất, bằng chứng và giả định còn chưa kiểm chứng.
- [ ] Phân tích cả thiết kế, kiểm thử, dữ liệu, phụ thuộc, vận hành và chi phí cơ hội.
- [ ] So sánh ít nhất phương án thay đổi với giữ hiện trạng, ghi rõ việc thêm, bỏ hoặc hoãn.
- [ ] Tính tổng công việc và phần dự phòng trên cùng đơn vị; không suy ngày công thành ngày lịch.
- [ ] Xác nhận người quyết định có thẩm quyền và phân biệt đề xuất, tiếp nhận với chấp thuận.
- [ ] Đặt điều kiện chấp nhận kiểm chứng được, gồm luồng thành công và ngoại lệ; không hạ chất lượng bắt buộc.
- [ ] Ghi bất lợi đã chấp nhận, người theo dõi và tín hiệu/thời điểm xem xét lại.
- [ ] Liên kết bản ghi tới backlog, tiêu chí, kế hoạch và thông điệp đã cập nhật; giữ dấu vết quyết định thay thế và hạn chế chia sẻ dữ liệu nhạy cảm.

## Kết luận

Quản lý thay đổi phạm vi giúp sản phẩm tiếp nhận bằng chứng mới mà vẫn giữ sự rõ ràng về cam kết. Mỗi thay đổi quan trọng cần được nối với một vấn đề người dùng, so sánh cùng các lựa chọn thật sự và chỉ rõ công việc hoặc rủi ro phải đánh đổi.

Một bản ghi hữu ích trả lời được: tại thời điểm đó nhóm biết gì, ai quyết định, vì sao chọn phương án này, điều gì bị bỏ và khi nào cần xem xét lại. Khi các câu trả lời đó được phản ánh nhất quán trong backlog, kế hoạch và trao đổi với những người liên quan, nhóm có thể thay đổi hướng đi mà không đánh mất trách nhiệm.

## Tài liệu tham khảo

1. [Ken Schwaber và Jeff Sutherland — The Scrum Guide 2020](https://scrumguides.org/scrum-guide.html). Tra cứu các mục The Sprint, Product Backlog, Sprint Backlog và Sprint Goal về quyền quản lý backlog, thương lượng phạm vi và bảo vệ mục tiêu Sprint.
2. [Các tác giả Agile Manifesto — Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html). Tra cứu nguyên tắc tiếp nhận yêu cầu thay đổi, bàn giao giá trị, nhịp làm việc bền vững và sự đơn giản; không diễn giải tiếp nhận thay đổi thành nhận mọi yêu cầu ngay lập tức.
3. [Microsoft Learn — Maintain an architecture decision record](https://learn.microsoft.com/azure/well-architected/architect-role/architecture-decision-record). Tra cứu cách ghi bối cảnh, lý do, lựa chọn và hệ quả của quyết định. Nguồn nói về kiến trúc; bài học vận dụng cách lưu dấu vết đó cho quyết định phạm vi sản phẩm, không coi đây là quy trình phê duyệt bắt buộc cho mọi tổ chức.
