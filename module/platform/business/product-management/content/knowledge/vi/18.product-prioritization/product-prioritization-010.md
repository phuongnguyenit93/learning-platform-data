# Xử lý yêu cầu từ khách hàng lớn và áp lực của các bên liên quan

> **Trọng tâm bài học:** Chuyển yêu cầu từ khách hàng lớn và sức ép nội bộ thành quyết định có bằng chứng, phương án và người chịu trách nhiệm. **Nguyên tắc cốt lõi:** Quy mô hợp đồng không tự tạo quyền ưu tiên; mọi thay đổi phải làm rõ việc bị dời, giới hạn cam kết và điều kiện xem xét lại.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Tách yêu cầu giải pháp khỏi vấn đề, bằng chứng và cam kết thương mại đang tồn tại.
- Đánh giá tác động của một yêu cầu lớn mà không đồng nhất giá trị hợp đồng với giá trị của tính năng.
- Đưa ra nhiều phương án, làm rõ chi phí cơ hội và đề xuất lựa chọn phù hợp với mục tiêu sản phẩm.
- Thiết lập quyền quyết định, cách phản hồi và điều kiện xem xét lại khi các bên chưa đồng thuận.
- Theo dõi kết quả sau quyết định, bao gồm giá trị thực tế, chi phí vận hành và chất lượng quan hệ khách hàng.

## 1. Bối cảnh và phạm vi

Một khách hàng lớn đề nghị làm tính năng riêng trước kỳ gia hạn. Bộ phận kinh doanh muốn chốt ngay để giữ doanh thu. Đội kỹ thuật cảnh báo rằng giải pháp sẽ tạo thêm một nhánh vận hành. Trong khi đó, nhóm sản phẩm đã hứa cải thiện trải nghiệm cho nhiều khách hàng khác.

Đây không chỉ là bài toán chọn tính năng. Đây là bài toán ra quyết định dưới áp lực, khi lợi ích, trách nhiệm và mức độ chắc chắn của thông tin không giống nhau. Product Manager (PM) cần biến sức ép thành một quyết định có căn cứ, có người chịu trách nhiệm và có thể xem lại khi dữ kiện thay đổi.

Trong phạm vi quản lý sản phẩm, xử lý tốt yêu cầu lớn nghĩa là giữ được cả ba việc: hiểu đúng vấn đề người dùng, bảo vệ khả năng phát triển bền vững của sản phẩm và đối thoại minh bạch với những người chịu ảnh hưởng. Không mặc định “khách hàng lớn luôn đúng”, cũng không dùng chiến lược làm lý do để từ chối nghe khách hàng.

## 2. Hiểu các nguồn áp lực nhưng không để áp lực thay thế bằng chứng

### 2.1. Mỗi bên nhìn thấy một phần khác nhau của bài toán

| Bên liên quan | Điều họ thường cần bảo vệ | Thông tin PM cần lấy từ họ |
| --- | --- | --- |
| Kinh doanh | Khả năng thắng giao dịch, gia hạn, uy tín với người mua | Ai yêu cầu, điều kiện mua thực sự, thời hạn, nội dung đã trao đổi |
| Chăm sóc khách hàng | Kết quả sử dụng và quan hệ với tài khoản | Người dùng bị kẹt ở đâu, tần suất, cách xử lý tạm thời, lịch sử hỗ trợ |
| Kỹ thuật và vận hành | Khả năng xây dựng, độ ổn định, chi phí duy trì | Phụ thuộc, giới hạn kỹ thuật, rủi ro triển khai, phương án ít phức tạp hơn |
| Thiết kế và nghiên cứu | Sự phù hợp với công việc thực tế của người dùng | Luồng làm việc, nhóm người dùng chịu ảnh hưởng, cách kiểm chứng giải pháp |
| Tài chính và pháp chế khi cần | Chất lượng doanh thu, điều khoản và nghĩa vụ | Cơ sở tính giá trị, điều khoản đã ký, ai có quyền xác nhận cam kết |
| Lãnh đạo | Hướng đi và kết quả chung của doanh nghiệp | Mục tiêu chiến lược, mức chấp nhận rủi ro, quyền phê duyệt ngoại lệ |

Không nên coi kinh doanh là “bên gây nhiễu”, hoặc kỹ thuật là “bên luôn nói không”. Mâu thuẫn thường cho thấy các bên đang tối ưu những kết quả khác nhau hoặc đang dựa trên những thông tin khác nhau.

PM có nhiệm vụ làm rõ sự khác nhau đó. Một cuộc họp ưu tiên không hiệu quả nếu mỗi bên chỉ lặp lại mức độ khẩn cấp của mình.

### 2.2. Bốn điều dễ bị đánh đồng

- **Tiếng nói mạnh** không đồng nghĩa với vấn đề nghiêm trọng nhất.
- **Khách hàng lớn** không đồng nghĩa với khách hàng đại diện cho phân khúc mục tiêu.
- **Có hạn chót** không đồng nghĩa với hạn chót có căn cứ bên ngoài.
- **Có người đề nghị làm** không đồng nghĩa với tổ chức đã cam kết làm.

Ví dụ, “cần trong tháng này” có thể xuất phát từ một quy định mới, lịch đưa hệ thống vào hoạt động, kỳ chốt doanh số hoặc đơn giản là mong muốn của người gửi. Các tình huống này cần cách xử lý khác nhau.

Ngược lại, đừng loại bỏ một yêu cầu chỉ vì nó đến từ một tài khoản duy nhất. Một khách hàng có thể đang bộc lộ sớm vấn đề mà cả phân khúc sẽ gặp. Điều cần kiểm tra là cơ chế tạo ra nhu cầu và khả năng nhu cầu đó xuất hiện ở những khách hàng phù hợp khác.

## 3. Tiếp nhận yêu cầu mà chưa tạo ra lời hứa

### 3.1. Phản hồi nhanh về quy trình, thận trọng về kết quả

Phản hồi đầu tiên nên xác nhận ba điều:

1. Đã hiểu điều khách hàng hoặc bên liên quan đang lo ngại.
2. Còn thông tin nào cần xác minh trước khi quyết định.
3. Khi nào và bởi ai họ sẽ nhận được cập nhật tiếp theo.

Có thể cam kết thời điểm phản hồi khi đã kiểm tra khả năng đáp ứng. Không nên cam kết tính năng hay ngày giao hàng trước khi xác nhận phạm vi, năng lực thực hiện và quyền phê duyệt.

Cần phân biệt rõ các trạng thái:

| Trạng thái | Nghĩa là gì | Chưa có nghĩa là gì |
| --- | --- | --- |
| Đã tiếp nhận | Yêu cầu đã có người theo dõi | Đã được đưa vào lộ trình |
| Đang khám phá | Đang kiểm chứng vấn đề hoặc phương án | Chắc chắn sẽ xây dựng |
| Đã quyết định ưu tiên | Tổ chức chọn đầu tư trong một phạm vi | Mọi biến thể yêu cầu đều được chấp nhận |
| Đã cam kết giao | Có phạm vi, người phê duyệt và điều kiện giao cụ thể | Có thể mở rộng phạm vi miễn phí |
| Đã phát hành | Chức năng sẵn sàng theo điều kiện công bố | Khách hàng đã sử dụng thành công hoặc giá trị đã được chứng minh |

Không dùng các từ như “đang xem xét”, “có trong kế hoạch” và “đã cam kết” thay thế cho nhau. Khi một bản mẫu được cho khách hàng xem, cần nói rõ đó là công cụ kiểm chứng, không tự động là sản phẩm sắp phát hành.

### 3.2. Lập một phiếu yêu cầu đủ để ra quyết định

Không cần một biểu mẫu quá dài. Với yêu cầu có khả năng thay đổi ưu tiên, tối thiểu nên ghi:

- **Người yêu cầu và người sử dụng:** người mua, quản trị viên và người dùng cuối có thể khác nhau.
- **Công việc bị cản trở:** họ muốn hoàn thành việc gì, tại bước nào, trong hoàn cảnh nào?
- **Hậu quả hiện tại:** mất thời gian, lỗi, không đáp ứng quy trình nội bộ hay không thể triển khai?
- **Tần suất và phạm vi:** bao nhiêu nhóm gặp, bao nhiêu lần, có bằng chứng nào?
- **Giải pháp được yêu cầu:** ghi đúng lời đề nghị nhưng không coi đó là phương án duy nhất.
- **Hạn chót và nguồn gốc:** mốc vận hành, kỳ gia hạn, điều khoản hay mong muốn?
- **Giá trị thương mại:** doanh thu hiện tại, cơ hội mới, chi phí phục vụ; nguồn và mức chắc chắn của từng con số.
- **Cam kết hiện có:** văn bản liên quan, nội dung đã hứa, người có thẩm quyền xác nhận.
- **Cách xử lý hiện tại:** giải pháp tạm thời có chấp nhận được không, trong bao lâu?
- **Người phụ trách và lần cập nhật tiếp theo:** tránh để yêu cầu trôi nổi giữa các bộ phận.

Chỉ đưa thông tin khách hàng và điều khoản cần thiết vào tài liệu quyết định; hạn chế người xem theo phạm vi công việc. Không sao chép dữ liệu nhạy cảm vào bản trình bày rộng rãi để tăng sức thuyết phục.

## 4. Từ yêu cầu tính năng đến vấn đề và bằng chứng

### 4.1. Dùng câu hỏi để mở phương án, không để tranh luận thắng thua

Giả sử khách hàng nói: “Chúng tôi cần thêm ba cấp phê duyệt.” PM có thể hỏi:

- Quyết định nào cần được phê duyệt, ai tham gia và điều gì xảy ra nếu bỏ sót?
- Có phải mọi giao dịch đều đi qua ba cấp, hay chỉ giao dịch vượt một ngưỡng?
- Quy trình hiện tại đang vận hành ở đâu? Có thể xem một trường hợp gần đây đã ẩn dữ liệu nhạy cảm không?
- Điều kiện nào khiến giải pháp được coi là đạt yêu cầu?
- Nếu chưa có chức năng này, công việc nào hoàn toàn không làm được? Việc nào chỉ chậm hơn?
- Một cách cấu hình khác hoặc kết hợp hệ thống hiện có có giải quyết được không?

Đích đến là mô tả vấn đề như sau:

> Người phụ trách tài chính cần chứng minh rằng các khoản vượt ngưỡng đã được hai vai trò độc lập chấp thuận trước khi thanh toán. Cách làm hiện tại yêu cầu đối chiếu thủ công và khó truy lại lịch sử.

Mô tả này mở ra nhiều phương án hơn “thêm ba màn hình duyệt”: điều kiện theo ngưỡng, phân quyền, lịch sử kiểm tra, tích hợp hoặc thay đổi quy trình triển khai.

### 4.2. Phân loại điều đã biết và điều còn là giả thuyết

Một yêu cầu có thể chứa nhiều phát biểu với độ tin cậy khác nhau:

| Phát biểu | Có thể kiểm chứng bằng gì? | Lưu ý |
| --- | --- | --- |
| Khách hàng yêu cầu tính năng | Thư, biên bản trao đổi, người yêu cầu xác nhận | Chưa chứng minh họ sẽ sử dụng |
| Đây là điều kiện gia hạn | Trao đổi với người quyết định, điều kiện trong đàm phán hoặc hợp đồng | Không suy ra từ lời kể vòng qua nhiều người |
| Nhiều khách hàng cùng cần | Các trường hợp cụ thể và vấn đề tương đồng | Nhiều phiếu trùng một tài khoản không phải nhiều khách hàng độc lập |
| Tính năng sẽ giảm công việc thủ công | Quan sát quy trình, mẫu thử, đo trước và sau | Có thể chỉ chuyển việc sang nhóm khác |
| Giải pháp có thể tái sử dụng | So sánh quy trình của khách hàng mục tiêu, đánh giá kiến trúc | Một giải pháp rất tổng quát vẫn có thể ít người dùng |

Không cần đợi đủ mọi bằng chứng mới hành động. Nếu thời gian ngắn, hãy tìm **bằng chứng rẻ nhất có thể làm thay đổi quyết định**. Ví dụ, một buổi xác minh với người có quyền quyết định gia hạn có thể giá trị hơn một bản thiết kế chi tiết cho tính năng chưa chắc cần.

### 4.3. Không biến khách hàng thành người chịu trách nhiệm cho ưu tiên nội bộ

Tránh câu hỏi dẫn dắt như “Nếu có tính năng này, anh chị chắc chắn ký chứ?”. Người được hỏi có thể muốn giúp hoặc còn phụ thuộc ngân sách, bảo mật và mua sắm. Hãy làm rõ các điều kiện độc lập còn lại và ai có thể xác nhận từng điều kiện.

Cũng không nên yêu cầu khách hàng lựa chọn giữa những dự án nội bộ mà họ không có đủ bối cảnh. PM chịu trách nhiệm cân đối danh mục; khách hàng cung cấp vấn đề, ràng buộc và phản hồi về phương án.

## 5. Đánh giá giá trị mà không để giá trị hợp đồng lấn át mọi thứ

### 5.1. Bắt đầu từ mục tiêu sản phẩm và phân khúc

Trước khi xếp hạng, cần trả lời:

- Mục tiêu của giai đoạn này là gì: kích hoạt, giữ chân, mở phân khúc mới, cải thiện độ tin cậy hay mục tiêu khác?
- Khách hàng đưa yêu cầu có thuộc phân khúc đã chọn không?
- Nếu làm tốt yêu cầu này, năng lực cốt lõi nào của sản phẩm được củng cố?
- Nếu lặp lại quyết định tương tự cho mười khách hàng nữa, sản phẩm sẽ trở thành thứ gì?

Câu hỏi cuối giúp phát hiện tình trạng sản phẩm dần trở thành tập hợp các dự án tùy biến. Tuy nhiên, chuyển sang phục vụ khách hàng doanh nghiệp có thể là một lựa chọn chiến lược hợp lý. Nếu vậy, cần quyết định rõ ở cấp danh mục: thay mục tiêu, mô hình triển khai, định giá, hỗ trợ và năng lực đội ngũ. Không nên âm thầm đổi chiến lược qua từng “ngoại lệ nhỏ”.

### 5.2. Tách các loại giá trị thương mại

**Doanh thu định kỳ hằng năm (ARR)** của một khách hàng cho biết quy mô quan hệ thương mại, không cho biết toàn bộ doanh thu đó do một tính năng tạo ra hay chắc chắn sẽ mất nếu không làm.

Với một yêu cầu giữ chân khách hàng, cần tách:

1. Quy mô doanh thu đang có.
2. Phần doanh thu thực sự liên quan đến vấn đề.
3. Khả năng khách hàng rời đi khi không có giải pháp.
4. Mức mà phương án đề xuất có thể làm giảm rủi ro đó.
5. Chi phí triển khai, duy trì và ảnh hưởng đến cơ hội khác.

Nếu chưa có cơ sở cho xác suất, dùng khoảng ước lượng và ghi rõ “chưa xác minh”, thay vì gán số thập phân để tạo cảm giác chính xác.

Tương tự, một cơ hội bán hàng chưa ký không phải doanh thu chắc chắn. Một khoản phí triển khai một lần không thể được so trực tiếp với doanh thu định kỳ nhiều năm mà không thống nhất thời hạn và cơ sở tính.

Khi cần so sánh tài chính, dùng cùng một khoảng thời gian và làm rõ đang xét doanh thu, lợi nhuận đóng góp hay dòng tiền. PM nên làm việc với người chịu trách nhiệm tài chính để chọn cơ sở phù hợp; không trừ trực tiếp số tuần kỹ thuật khỏi số tiền ARR rồi gọi đó là lợi nhuận.

### 5.3. Tính tổng chi phí sở hữu, không chỉ chi phí viết mã

Một yêu cầu riêng có thể phát sinh:

- Khám phá, thiết kế, phát triển, kiểm thử và đưa vào sử dụng.
- Hướng dẫn, tài liệu, đào tạo đội hỗ trợ và di chuyển dữ liệu nếu có.
- Kiểm thử hồi quy mỗi lần hệ thống thay đổi.
- Theo dõi, xử lý lỗi và hỗ trợ các biến thể cấu hình.
- Chi phí tích hợp hoặc phụ thuộc một nhà cung cấp.
- Chi phí loại bỏ khi khách hàng không dùng hoặc chấm dứt hợp đồng.

Ví dụ giả định: làm riêng mất 8 tuần-kỹ-thuật, sau đó dự kiến duy trì 0,5 tuần-kỹ-thuật mỗi quý. Trong bốn quý vận hành sau triển khai, tổng nỗ lực ước tính là:

```text
8 + (0,5 × 4) = 10 tuần-kỹ-thuật
```

Đây là đơn vị công sức, không phải chi phí tiền mặt và cũng không phải lịch giao hàng. Hai kỹ sư tham gia không mặc nhiên làm thời gian lịch giảm một nửa vì còn phụ thuộc và công việc khó chia song song.

Nếu có một phương án nền tảng mất 11 tuần-kỹ-thuật và duy trì 0,25 tuần mỗi quý, tổng tương ứng là 12 tuần-kỹ-thuật. Phương án đó chỉ đáng chọn khi giá trị dùng chung, rủi ro và khả năng đáp ứng thời điểm cần thiết bù được phần đầu tư thêm. “Tổng quát hơn” không tự động nghĩa là “tốt hơn”.

### 5.4. Hiển thị chi phí cơ hội bằng việc cụ thể

Đừng chỉ viết “ảnh hưởng roadmap”. Hãy nêu:

> Nếu nhận hạng mục này trong quý, hạng mục cải thiện khởi tạo nhóm sẽ bị dời khỏi năng lực hiện có. Mục tiêu giảm thời gian đạt giá trị đầu tiên cần được điều chỉnh hoặc cấp lại nguồn lực.

Nguồn lực bổ sung cũng không miễn phí. Người mới cần hướng dẫn; một số nút thắt nằm ở kiến trúc, chuyên môn hoặc kiểm thử chứ không nằm ở tổng số người.

Có thể dùng RICE, WSJF hoặc bảng tiêu chí để hỗ trợ so sánh nếu tổ chức đã thống nhất cách dùng. Nhưng không nên điều chỉnh trọng số sau khi biết ai là người đề nghị để tạo kết quả mong muốn. Nghĩa vụ đã xác nhận, rủi ro không chấp nhận được và mục tiêu chiến lược cần được thể hiện rõ, không bị che trong một điểm tổng hợp.

## 6. Tạo tập phương án trước khi chọn “làm” hay “không làm”

Một quyết định tốt thường so sánh ít nhất hai phương án khả thi và phương án giữ nguyên hiện trạng.

| Phương án | Khi đáng cân nhắc | Điều phải kiểm tra |
| --- | --- | --- |
| Cấu hình bằng năng lực hiện có | Vấn đề được giải quyết mà không thêm logic mới | Có thực sự đáp ứng tiêu chí, quyền truy cập và khả năng vận hành không? |
| Giải pháp tạm thời có giới hạn | Nhu cầu gấp nhưng chưa đủ bằng chứng để đầu tư lớn | Ai làm, chi phí, giới hạn quy mô, ngày hết hạn và đường thoát? |
| Tích hợp với công cụ phù hợp | Năng lực đã có ở nơi khác, không phải lợi thế cốt lõi | Độ tin cậy, bảo vệ dữ liệu, chi phí và trách nhiệm hỗ trợ |
| Bản tối thiểu dùng chung | Nhiều khách hàng mục tiêu có cùng vấn đề | Phần lõi chung đã được kiểm chứng hay chỉ là giả định? |
| Phát triển riêng có điều kiện | Giá trị đủ lớn, phạm vi rõ và có năng lực duy trì | Ai tài trợ, quyền sở hữu, mức hỗ trợ, điều kiện kết thúc? |
| Đưa vào đợt sau hoặc không làm | Không phù hợp, chưa đủ giá trị hoặc rủi ro quá cao | Nói rõ lý do, phương án khác và điều kiện có thể đổi quyết định |

Phân biệt **cấu hình** với **nhánh sản phẩm riêng**. Một cờ bật/tắt không làm chi phí biến thể biến mất: vẫn cần thiết kế tương tác, kiểm thử tổ hợp, phân quyền và hỗ trợ. Nếu chỉ một khách hàng dùng một nhánh logic, phải nhìn nhận chi phí như một lựa chọn tùy biến, dù mã nằm chung kho.

Phí khách hàng đồng tài trợ có thể làm thay đổi bài toán tài chính, nhưng không tự giải quyết xung đột chiến lược, rủi ro hay nút thắt năng lực. Mọi điều khoản thương mại mới cần được người có thẩm quyền xem xét trước khi trao đổi như một đề nghị chính thức.

Sơ đồ sau thể hiện luồng xử lý yêu cầu. Nhánh sự cố hoặc nghĩa vụ cần xử lý khẩn phải được đánh giá bởi đầu mối có thẩm quyền; các phương án còn lại vẫn phải qua quyết định và xác nhận trước khi trở thành cam kết.

```mermaid
flowchart TD
    A["Tiếp nhận và ghi trạng thái chưa cam kết"] --> B["Kiểm tra ràng buộc và nguồn của hạn chót"]
    B --> C{"Cần quy trình khẩn chuyên trách?"}
    C -->|Có| D["Chuyển đầu mối có thẩm quyền đánh giá"]
    C -->|Không| E["Xác minh vấn đề và điều kiện thương mại"]
    D --> F["So sánh phương án và công việc phải dời"]
    E --> F
    F --> G["Người có quyền chốt lựa chọn và giới hạn"]
    G --> H["Thông báo đúng trạng thái được phê duyệt"]
    H --> I["Thực hiện trong phạm vi và đo kết quả"]
    I --> J{"Có bằng chứng mới hoặc tới mốc xem lại?"}
    J -->|Có| B
    J -->|Chưa| I
```

## 7. Sản phẩm mẫu: quyết định yêu cầu trước kỳ gia hạn

### 7.1. Dữ kiện giả định

Một sản phẩm quản lý quy trình cho doanh nghiệp có các dữ kiện sau. Các số liệu chỉ phục vụ học tập, không phải chuẩn tham chiếu thị trường.

- ARR toàn sản phẩm: 12 tỷ đồng; khách hàng An Phát đóng góp 1,2 tỷ đồng, tương đương 10%.
- An Phát dự kiến gia hạn sau 60 ngày và muốn có luồng phê duyệt riêng.
- Người quản trị của An Phát gọi đây là yêu cầu quan trọng. Chưa xác nhận với người có quyền quyết định rằng thiếu tính năng sẽ làm họ không gia hạn; chưa có nghĩa vụ giao tính năng này được xác nhận.
- Chiến lược hiện tại vẫn tập trung vào doanh nghiệp vừa. Mục tiêu 90 ngày là giảm thời gian từ đăng ký đến khi nhóm làm việc đầu tiên hoạt động, từ 5 ngày xuống 2 ngày.
- Năng lực còn phân bổ được của nhóm trong 90 ngày là 12 tuần-kỹ-thuật, đã trừ nghỉ phép và hoạt động thường xuyên. Các ước lượng dưới đây dùng cùng cách tính công sức.

| Hạng mục | Nỗ lực ước tính | Căn cứ và giới hạn |
| --- | --- | --- |
| Cải thiện độ tin cậy của luồng đang có | 4 tuần-kỹ-thuật | Đã được thống nhất là ràng buộc không loại khỏi kỳ này |
| Đơn giản hóa việc khởi tạo nhóm | 6 tuần-kỹ-thuật | Quan sát thấy điểm nghẽn ở nhiều khách hàng mục tiêu; tác động sau phát hành vẫn cần đo |
| Luồng phê duyệt riêng cho An Phát | 8 tuần-kỹ-thuật | Ước lượng ban đầu; chưa gồm duy trì dài hạn |
| Kiểm chứng cách đáp ứng bằng cấu hình hiện có | 1 tuần-kỹ-thuật | Có thể tạo bằng chứng và bản mẫu, chưa phải cam kết triển khai hoàn chỉnh |
| Khoảng dự phòng đang giữ | 1 tuần-kỹ-thuật | Dành cho bất định, không coi là nguồn lực vô hạn |

Các công việc phải được xếp trong một lịch có phụ thuộc. Tổng công sức đủ năng lực không chứng minh chắc chắn có thể giao trước mốc 60 ngày.

### 7.2. Điều không nên kết luận

- Không kết luận “làm tính năng sẽ tạo thêm 1,2 tỷ đồng”. Đây là doanh thu hiện có và phần phụ thuộc tính năng chưa rõ.
- Không kết luận “chỉ một khách hàng cần nên không làm”. Chưa kiểm tra xem vấn đề có phổ biến trong phân khúc hay không.
- Không hứa “kịp gia hạn” bằng cách lấy 8 tuần chia cho số kỹ sư.
- Không gọi 1 tuần kiểm chứng là “đã có giải pháp cho khách hàng”.

### 7.3. Làm rõ đánh đổi về năng lực

Nếu chọn làm ngay tính năng riêng:

```text
4 tuần độ tin cậy + 8 tuần tính năng riêng = 12 tuần-kỹ-thuật
```

Năng lực danh nghĩa đã hết. Hạng mục khởi tạo nhóm bị dời và khoảng dự phòng không còn. Nếu ước lượng tăng hoặc phát sinh sự cố, nhóm không có chỗ hấp thụ mà không thay đổi kế hoạch.

Một lựa chọn khác là:

```text
4 tuần độ tin cậy
+ 6 tuần đơn giản hóa khởi tạo nhóm
+ 1 tuần kiểm chứng phương án cấu hình
+ 1 tuần dự phòng
= 12 tuần-kỹ-thuật
```

Lựa chọn này giữ hướng đầu tư hiện tại và mua thêm thông tin về yêu cầu An Phát. Nó chưa bảo đảm giữ được khách hàng và chưa bảo đảm phương án cấu hình hoạt động. Vì vậy, phải đi kèm một thời điểm ra quyết định tiếp theo, không phải kéo dài khám phá vô hạn.

### 7.4. Đề xuất và điều kiện làm thay đổi đề xuất

Với dữ kiện hiện tại, PM có thể đề xuất lựa chọn thứ hai. Lý do chính không phải An Phát nhỏ hay không quan trọng, mà là chi phí đổi hướng đã rõ trong khi điều kiện gia hạn và tính cần thiết của giải pháp riêng chưa rõ.

Trong tuần kiểm chứng, nhóm cần:

1. Cùng người phụ trách tài khoản xác nhận quy trình, tiêu chí chấp nhận và người quyết định gia hạn.
2. Kiểm tra cách cấu hình hiện tại trên dữ liệu phù hợp, không đưa dữ liệu thật nhạy cảm vào bản mẫu tùy tiện.
3. Kiểm chứng vấn đề với một số khách hàng mục tiêu khác, không hứa cùng một tính năng cho họ.
4. Cập nhật ước lượng, phụ thuộc và thời gian lịch trước khi đưa ra cam kết.

Quyết định cần được mở lại nếu xuất hiện dữ kiện có sức nặng, chẳng hạn:

- Một nghĩa vụ đã ký được người có thẩm quyền xác nhận là có liên quan.
- Người quyết định gia hạn xác nhận đây là điều kiện then chốt, và phương án thay thế không đáp ứng.
- Nhiều khách hàng mục tiêu có cùng công việc chưa được giải quyết, làm thay đổi đánh giá về giá trị dùng chung.
- Phương án khả thi giảm đáng kể công sức hoặc rủi ro so với ước lượng ban đầu.
- Lãnh đạo chủ động thay mục tiêu chiến lược và chấp nhận việc dời hạng mục khác.

Không đặt điều kiện kiểu “xem lại nếu khách hàng thúc mạnh hơn”. Cường độ thúc giục không phải bằng chứng mới. Cũng không tự động đổi quyết định khi một tín hiệu xuất hiện; cần cân đối lại toàn bộ lựa chọn với dữ kiện đã cập nhật.

### 7.5. Đầu ra hoàn chỉnh: bản ghi quyết định kiểm chứng An Phát

Đây là bản ghi mô phỏng tại thời điểm có các dữ kiện ở mục 7.1, **chưa** có kết quả kiểm chứng của bài thực hành 4. Giả định bổ sung riêng cho mẫu: lãnh đạo sản phẩm có quyền phê duyệt trong năng lực 12 tuần-kỹ-thuật; các đầu mối đã xác nhận lịch kiểm chứng từ ngày làm việc D1 đến D5 và phiên chốt lại cuối D5. Lịch này được xác nhận riêng, không suy ra tự động từ đơn vị công sức.

| Trường quyết định | Nội dung đã chốt trong mẫu |
| --- | --- |
| Mã và trạng thái | AP-01; phê duyệt kiểm chứng có giới hạn, chưa phê duyệt xây luồng riêng |
| Vấn đề cần xác minh | An Phát cần kiểm soát phê duyệt trước khi hoàn tất quy trình; chưa rõ cấu hình sẵn có đáp ứng đến đâu và ai xác nhận điều kiện gia hạn |
| Mục tiêu cần bảo vệ | Giảm thời gian khởi tạo nhóm từ 5 xuống 2 ngày trong 90 ngày; giữ hạng mục độ tin cậy 4 tuần-kỹ-thuật |
| Lựa chọn đã cân nhắc | Làm riêng ngay: 4 + 8 = 12, dời khởi tạo và hết dự phòng; giữ nguyên không kiểm chứng: chưa giảm bất định của An Phát; kiểm chứng giới hạn: 4 + 6 + 1 + 1 = 12 |
| Quyết định và phạm vi | Chọn kiểm chứng 1 tuần-kỹ-thuật; dựng cấu hình thử trên dữ liệu đã ẩn thông tin nhạy cảm, kiểm tra tiêu chí và xác nhận điều kiện thương mại; không xây nhánh sản phẩm riêng |
| Đánh đổi và rủi ro | Dùng hết 12 tuần-kỹ-thuật đã phân bổ nhưng còn 1 tuần dự phòng bên trong kế hoạch; kiểm chứng không bảo đảm gia hạn và có thể cho thấy phải đổi kế hoạch |
| Trách nhiệm | PM tổng hợp bằng chứng; kỹ thuật xác nhận cấu hình và ước lượng; phụ trách tài khoản xác nhận người quyết định và điều kiện gia hạn; lãnh đạo sản phẩm phê duyệt thay ưu tiên |
| Kết quả phải bàn giao cuối D5 | Bảng đạt/không đạt từng tiêu chí, nguồn xác nhận điều kiện gia hạn, ước lượng cập nhật và khuyến nghị tiếp theo; ghi “chưa xác nhận” thay vì tự điền dữ kiện thiếu |
| Quyền thông báo | Phụ trách tài khoản thông báo lịch cập nhật D5 và phạm vi kiểm chứng đã duyệt; không xác nhận ngày giao tính năng riêng |
| Xem lại và kết thúc vòng này | Cuối D5, hoặc sớm hơn nếu xác nhận nghĩa vụ liên quan; người có quyền chọn dừng, đổi hướng hoặc phê duyệt phạm vi tiếp theo, không tự kéo dài khám phá |

**Tiêu chí nghiệm thu quyết định theo Given–When–Then:**

| Mã | Given: điều kiện | When: sự kiện | Then: hành vi phải đạt |
| --- | --- | --- | --- |
| AP-AC1 | Chỉ AP-01 được phê duyệt, chưa có cam kết giao | Kinh doanh soạn phản hồi cho An Phát | Phản hồi phân biệt kiểm chứng với giao tính năng, có mốc D5 và không chứa ngày giao chưa được duyệt |
| AP-AC2 | Cấu hình đang được thử trên bộ dữ liệu đã chuẩn bị | Một tiêu chí quan trọng không đạt | Ghi tiêu chí thất bại và bằng chứng, đưa phương án khác tới phiên quyết định; không gọi bản mẫu là giải pháp sẵn sàng |
| AP-AC3 | Đến cuối D5 nhưng người quyết định gia hạn chưa xác nhận | PM hoàn tất báo cáo | Báo rõ điểm chưa xác nhận và rủi ro; lãnh đạo chọn bước tiếp theo, không mặc định gia hạn chắc chắn hoặc khám phá tự gia hạn |

**Ba điểm phân tích thiết kế:**

1. **Phê duyệt một bước có thể kiểm chứng thay vì toàn bộ tính năng:** chi phí đổi hướng của phương án làm riêng đã rõ, còn hai giả thuyết quan trọng chưa rõ. Một vòng kiểm chứng có giới hạn mua thông tin mà chưa tạo nghĩa vụ vận hành dài hạn.
2. **Tách người cung cấp bằng chứng, người quyết định và người thông báo:** kỹ thuật không xác nhận điều kiện mua, kinh doanh không tự xác nhận năng lực giao. Cách tách này giảm lời hứa vượt thẩm quyền nhưng vẫn giữ một đầu mối đối thoại với khách hàng.
3. **Ghi cả năng lực và mốc lịch:** 12 tuần-kỹ-thuật là ngân sách công sức; lịch D1–D5 là giả định đã được xác nhận riêng. Cách ghi ngăn việc dùng phép chia công sức để hứa kịp mốc gia hạn 60 ngày.

**Nhánh ngoại lệ:** nếu trong D2 xuất hiện tài liệu được đầu mối có thẩm quyền xác nhận là nghĩa vụ giao liên quan, PM chuyển ngay việc đánh giá nghĩa vụ và ảnh hưởng cho đầu mối đó, đồng thời cập nhật phương án, năng lực và công việc bị dời. AP-01 phải được xem lại sớm; không chờ hết D5 nhưng cũng không coi nghĩa vụ mới là quyền tự ý bỏ qua kiểm tra an toàn hay tự hứa lịch giao.

## 8. Tổ chức quyền quyết định và xử lý leo thang

### 8.1. Phân biệt quyền đóng góp với quyền phê duyệt

Tùy cấu trúc tổ chức, người ra quyết định có thể khác nhau. Điểm bắt buộc là phải biết rõ trước khi tạo lời hứa:

- Ai thu thập và tổng hợp bằng chứng?
- Ai xác nhận ước lượng, rủi ro kỹ thuật và khả năng vận hành?
- Ai xác nhận các dữ kiện thương mại và nghĩa vụ liên quan?
- Ai quyết định thay ưu tiên trong phạm vi năng lực hiện có?
- Ai phê duyệt ngoại lệ vượt mục tiêu, ngân sách hoặc ràng buộc đã thống nhất?
- Ai được phép thông báo cam kết ra ngoài?

Một cấu hình minh họa: PM đưa khuyến nghị; trưởng kỹ thuật xác nhận tính khả thi; người phụ trách tài khoản xác nhận tình hình khách hàng; lãnh đạo sản phẩm quyết định thay đổi danh mục trong thẩm quyền. Pháp chế hoặc tài chính tham gia khi nội dung quyết định cần chuyên môn của họ. Đây không phải khuôn quyền hạn áp dụng cho mọi công ty.

PM không nên tự suy diễn nghĩa vụ từ một câu trong hợp đồng. Hãy chuyển đúng câu hỏi cho người có thẩm quyền, đồng thời tiếp tục phần phân tích độc lập như phương án, ước lượng và tác động lộ trình.

### 8.2. Cuộc họp quyết định cần có đầu ra cụ thể

Có thể dùng trình tự ngắn:

1. Nhắc lại mục tiêu và quyết định đang cần đưa ra.
2. Nêu dữ kiện đã xác nhận, giả thuyết và điều chưa biết.
3. So sánh phương án, bao gồm phương án không làm ngay.
4. Gọi tên hạng mục phải dời và rủi ro mỗi phương án.
5. Người có quyền quyết định chốt lựa chọn, điều kiện và ngày xem lại.
6. Chốt ai thông báo cho ai, dùng thông điệp nào.

Đồng thuận là hữu ích nhưng không nên biến thành điều kiện “mọi người đều phải thích”. Nếu còn bất đồng, ghi nhận ngắn gọn lập luận và dữ kiện còn thiếu, rồi chuyển người có quyền quyết định. Không tổ chức bỏ phiếu theo số người tham gia nếu trách nhiệm và thông tin không được phân bổ như nhau.

### 8.3. Ngoại lệ cần có giới hạn và lối ra

Nếu tổ chức quyết định nhận một yêu cầu ngoài định hướng thông thường, nên ghi rõ:

- Lý do ngoại lệ và người phê duyệt.
- Phạm vi được nhận, phần bị loại trừ và tiêu chí chấp nhận.
- Nguồn lực lấy từ đâu, hạng mục nào đổi lịch.
- Chủ sở hữu chi phí bảo trì, hỗ trợ và vận hành.
- Điều kiện mở rộng thành năng lực dùng chung hoặc kết thúc giải pháp riêng.
- Mốc kiểm tra lại sau khi có dữ liệu sử dụng.

Nếu các ngoại lệ lặp lại, cần xem lại chiến lược và mô hình kinh doanh thay vì chỉ siết biểu mẫu. Một danh mục đầy ngoại lệ là tín hiệu rằng hướng đi được tuyên bố có thể không còn phản ánh cách doanh nghiệp thực sự vận hành.

## 9. Giao tiếp quyết định mà vẫn giữ quan hệ

### 9.1. Với kinh doanh: cùng chịu trách nhiệm cho kết quả

Thay vì “sản phẩm không nhận yêu cầu của sales”, có thể nói:

> Mình hiểu rủi ro của kỳ gia hạn này. Hiện chúng ta chưa xác nhận rằng luồng riêng là điều kiện quyết định. Nếu làm ngay, phần đơn giản hóa khởi tạo nhóm sẽ rời khỏi kỳ này. Đề xuất của mình là dành một tuần kiểm chứng cách cấu hình và làm rõ tiêu chí với người quyết định của khách hàng, rồi chốt lại. Trước đó, mình chưa có cơ sở xác nhận ngày giao tính năng riêng.

Thông điệp này thừa nhận lợi ích chung, chỉ ra đánh đổi và đưa ra một bước tiếp theo có giới hạn. Không hạ thấp yêu cầu và không chuyển toàn bộ việc xác minh cho bộ phận khác.

### 9.2. Với khách hàng: giải thích từ công việc của họ

Không cần công khai điểm xếp hạng nội bộ hoặc nói “khách hàng khác quan trọng hơn”. Có thể dùng khung:

> Chúng tôi hiểu anh chị cần kiểm soát việc phê duyệt trước khi đưa quy trình vào vận hành. Hiện đội ngũ đang kiểm tra xem cấu hình hiện có đáp ứng được các tiêu chí đã thống nhất hay không. Chúng tôi chưa cam kết phát triển luồng riêng hoặc thời điểm cung cấp. Mốc cập nhật tiếp theo đã thống nhất là [ngày]; khi đó chúng tôi sẽ thông báo phương án khả thi, giới hạn và bước tiếp theo.

Chỉ điền ngày sau khi người phụ trách đã xác nhận. Nếu quyết định không làm, hãy nói rõ trong phạm vi nào và trong khoảng kế hoạch nào, đưa ra phương án khác nếu thực sự có. Không dùng “đưa vào backlog” như một lời hứa mơ hồ để kết thúc cuộc nói chuyện.

### 9.3. Với lãnh đạo: đưa lựa chọn, không chỉ đưa vấn đề

Một bản tóm tắt quyết định nên đủ ngắn để đọc nhanh:

```text
Quyết định cần chốt:
Có thay hạng mục khởi tạo nhóm bằng luồng phê duyệt riêng trong kỳ này không?

Dữ kiện đã biết:
An Phát chiếm 10% ARR; mốc gia hạn dự kiến sau 60 ngày.
Năng lực hiện tại không đủ làm cả hai mà giữ mọi ràng buộc.

Điều chưa biết:
Luồng riêng có thực sự là điều kiện gia hạn?
Cấu hình hiện tại có đáp ứng công việc cốt lõi?

Khuyến nghị:
Giữ hướng đầu tư hiện tại, dùng một tuần kiểm chứng có giới hạn.

Đánh đổi:
Chưa giải quyết ngay yêu cầu riêng; vẫn tồn tại rủi ro thương mại.
Làm ngay sẽ dời hạng mục khởi tạo nhóm và dùng hết năng lực dự phòng.

Cần người quyết định xác nhận:
Chọn phương án, người chịu trách nhiệm, mốc xem lại và quyền cam kết.
```

Nếu lãnh đạo chọn phương án khác khuyến nghị, PM cần ghi nhận quyết định và tổ chức thực hiện trong phạm vi đã thống nhất. Không âm thầm giữ lộ trình cũ, cũng không coi một chỉ đạo đổi ưu tiên là cho phép bỏ qua yêu cầu an toàn hoặc nghĩa vụ cần xác minh.

## Lỗi thường gặp và cách sửa

### “Lỡ hứa với khách hàng rồi”

**Biểu hiện sai:** nghe kể rằng đã hứa rồi nên coi tính năng tự động được ưu tiên, hoặc lập tức phủ nhận lời hứa với khách hàng. **Hệ quả:** tổ chức có thể vừa bỏ lỡ nghĩa vụ thực sự, vừa phát đi thông điệp mâu thuẫn làm mất lòng tin.

**Cách sửa:** xác minh chính xác ai đã nói gì, bằng kênh nào, có điều kiện hay không. Phân biệt một lời trao đổi dự kiến với cam kết được phê duyệt. Không phủ nhận ngay với khách hàng và không mặc định đội sản phẩm phải nhận mọi lời hứa. Người chịu trách nhiệm thương mại và người có thẩm quyền cần thống nhất cách xử lý; PM cung cấp phạm vi, phương án và hậu quả của từng lựa chọn.

### “Đây là chỉ đạo của lãnh đạo”

**Biểu hiện sai:** thêm chỉ đạo vào kế hoạch nhưng giữ nguyên mọi mục tiêu, lịch và nguồn lực cũ. **Hệ quả:** ưu tiên đã thay đổi trên lời nói nhưng không có quyết định về công việc bị dời; đội ngũ gánh một kế hoạch quá tải.

**Cách sửa:** tôn trọng quyền quyết định nhưng làm rõ kết quả mong muốn. Hỏi xem mục tiêu nào được ưu tiên hơn và hạng mục nào được phép dời. Cung cấp đánh đổi ngắn gọn bằng dữ kiện. Không cần tái tranh luận sau khi đã chốt, trừ khi có bằng chứng mới hoặc ràng buộc chưa được xem xét.

### “Khách hàng trả tiền nên cứ làm riêng”

**Biểu hiện sai:** dùng khoản phí trả trước làm lý do duy nhất để nhận một nhánh tùy biến. **Hệ quả:** doanh thu một lần che mất chi phí hỗ trợ nhiều kỳ và nguồn lực lấy khỏi mục tiêu dùng chung.

**Cách sửa:** tính cả duy trì, hỗ trợ và chi phí cơ hội. Kiểm tra năng lực bán và vận hành phần tùy biến. Nếu chọn mô hình dịch vụ tùy biến, hãy quản lý nó như một lựa chọn kinh doanh có giá và trách nhiệm rõ ràng, không giấu nó trong năng lực sản phẩm dùng chung.

### “Chỉ sửa rất nhỏ thôi”

**Biểu hiện sai:** ước lượng bằng số dòng mã hoặc chỉ đếm thời gian lập trình. **Hệ quả:** quyền truy cập, kiểm thử biến thể và hỗ trợ không được lên kế hoạch; thay đổi “nhỏ” làm phát sinh lỗi hoặc trì hoãn không dự kiến.

**Cách sửa:** yêu cầu ước lượng đúng phần việc cần thiết: thiết kế, quyền truy cập, kiểm thử, dữ liệu, theo dõi và hỗ trợ. Một thay đổi ít dòng mã có thể tạo nghĩa vụ lâu dài. Đồng thời, nếu kiểm chứng cho thấy thực sự nhỏ và an toàn, hãy cập nhật quyết định thay vì giữ quy trình nặng một cách máy móc.

### “Mất khách hàng này thì ai chịu?”

**Biểu hiện sai:** bảo đảm chắc chắn giữ được khách hàng nếu xây tính năng, hoặc tìm một người chịu lỗi trước khi phân tích các điều kiện gia hạn. **Hệ quả:** nỗi sợ thay thế bằng chứng; ngân sách, giá, mua sắm và các nguyên nhân rời bỏ khác bị bỏ qua.

**Cách sửa:** không trả lời bằng lời bảo đảm không thể kiểm chứng. Nêu rõ rủi ro ở mọi phương án, cách giảm rủi ro và quyền chấp nhận rủi ro. Trách nhiệm được thể hiện bằng quyết định có thông tin và theo dõi kết quả, không phải bằng việc tìm người gánh một kết quả vốn còn bất định.

### Có rủi ro bảo mật, sự cố nghiêm trọng hoặc nghĩa vụ bắt buộc

**Biểu hiện sai:** đưa sự cố nghiêm trọng vào bảng điểm tính năng thông thường, hoặc bỏ kiểm tra an toàn vì khách hàng thúc gấp. **Hệ quả:** việc cần ứng phó có thể bị trì hoãn, hoặc giải pháp gấp làm mở rộng thiệt hại.

**Cách sửa:** đưa vấn đề vào quy trình ứng phó và đánh giá của người có thẩm quyền, không dùng bảng điểm tính năng thông thường để trì hoãn. PM cần làm rõ phạm vi và tác động để lập lại kế hoạch. Mức cấp bách không đồng nghĩa với cho phép triển khai một phương án chưa đạt các ràng buộc an toàn cần thiết.

## 10. Ghi lại và theo dõi sau quyết định

Một bản ghi quyết định có thể gồm:

| Mục | Nội dung cần lưu |
| --- | --- |
| Bối cảnh | Mục tiêu, khách hàng hoặc nhóm người dùng, hạn chót có căn cứ |
| Bằng chứng | Dữ kiện, nguồn, thời điểm và mức chắc chắn |
| Phương án | Các lựa chọn đã cân nhắc, kể cả không làm ngay |
| Quyết định | Làm gì, không làm gì, phạm vi và người phê duyệt |
| Đánh đổi | Công việc bị dời, rủi ro được chấp nhận, nguồn lực thay đổi |
| Thực hiện | Chủ sở hữu, mốc tiếp theo, thông điệp nội bộ và bên ngoài |
| Xem lại | Tín hiệu mở lại quyết định, ngày đánh giá và chỉ số kết quả |

Theo dõi ít nhất ba lớp kết quả:

1. **Công việc người dùng:** quy trình có hoàn thành được không, mất bao lâu, lỗi hoặc đối chiếu thủ công có giảm không?
2. **Kết quả thương mại:** gia hạn, sử dụng, mở rộng và chi phí phục vụ thay đổi thế nào?
3. **Sức khỏe danh mục:** công việc dùng chung bị dời bao nhiêu, phần tùy biến tốn bao nhiêu công duy trì, có bao nhiêu ngoại lệ còn mở?

Có thể bổ sung chỉ số vận hành quy trình như tỷ lệ yêu cầu có người phụ trách, thời gian từ tiếp nhận đến phản hồi có căn cứ và tỷ lệ cam kết chưa được phê duyệt. Không dùng số lượng yêu cầu được nhận làm thước đo thành công duy nhất; nhận càng nhiều chưa chắc tạo càng nhiều giá trị.

Nếu khách hàng gia hạn sau khi có tính năng, chỉ riêng sự kiện đó chưa chứng minh tính năng là nguyên nhân duy nhất. Cần nhìn cả mức sử dụng, phản hồi và các yếu tố khác như thay đổi giá hoặc điều khoản. Nếu khách hàng vẫn rời đi, cũng cần xem lại giả thuyết ban đầu thay vì kết luận mọi yêu cầu tương tự đều vô giá trị.

Giải pháp tạm thời phải có lần kiểm tra tiếp theo. Nếu không có người sở hữu ngày hết hạn, giải pháp tạm thời dễ trở thành nghĩa vụ vận hành không được tính vào kế hoạch.

## Bài thực hành

Các bài 1–3 là tình huống giả định độc lập, không cộng năng lực hoặc chi phí với nhau hay với An Phát. Bài 4 tiếp tục đúng dữ kiện của sản phẩm mẫu.

### Bài 1. Tách yêu cầu giải pháp khỏi vấn đề

**Dữ kiện:** khách hàng Bình Minh có ARR 600 triệu đồng. Kinh doanh chuyển câu “cần xuất mọi dữ liệu sang bảng tính trước thứ Sáu”. Người sử dụng đang mất 2 giờ mỗi tuần đối chiếu trạng thái đơn với hệ thống kế toán. Chưa có xác nhận từ người quyết định mua; chưa rõ bộ dữ liệu nào được phép xuất. Thứ Sáu mới là ngày do nhân viên kinh doanh đề nghị.

**Đầu ra:** viết phiếu tiếp nhận gồm 5 trường: giải pháp được yêu cầu, vấn đề, bằng chứng đã có, điều chưa xác nhận và trạng thái cam kết. Viết thêm 3 câu hỏi kiểm chứng giúp quyết định bước tiếp theo mà không hứa tính năng hoặc xin dữ liệu nhạy cảm chưa cần thiết.

### Bài 2. Xử lý lời hứa và nhánh rủi ro

**Dữ kiện:** khách hàng Hòa Bình gia hạn sau 20 ngày. Trong thư trước đó, người phụ trách tài khoản viết “đã có trong roadmap”, nhưng hệ thống không ghi phạm vi hay người phê duyệt giao. Đầu mối an toàn nội bộ đồng thời báo cáo nghi ngờ một vai trò có thể xem bản ghi ngoài phạm vi được cấp; mức độ và phạm vi chưa được xác minh. Người quản trị muốn nhân tiện thêm báo cáo mới.

**Đầu ra:** lập trình tự 4 bước xử lý, tách nghi vấn truy cập khỏi yêu cầu báo cáo và việc xác minh lời hứa. Soạn phản hồi nội bộ 3 câu cho người phụ trách tài khoản, có chủ sở hữu và điều kiện cho lần cập nhật tiếp theo, không kết luận sẵn về sự cố hay nghĩa vụ hợp đồng.

### Bài 3. So sánh nỗ lực trọn vòng đời

**Dữ kiện:** cùng một vấn đề của khách hàng Minh Tâm có hai phương án. Làm riêng cần 4 tuần-kỹ-thuật ban đầu và 0,75 tuần mỗi quý duy trì. Làm dùng chung cần 5,5 tuần ban đầu và 0,25 tuần mỗi quý duy trì. So sánh cả hai trong **bốn quý vận hành sau triển khai**; không có khoản công sức nào khác trong phạm vi bài. Ngân sách cho toàn khoảng so sánh là 7 tuần-kỹ-thuật. Chưa xác nhận khách hàng khác có cùng tiêu chí và chưa lập lịch phụ thuộc trước kỳ gia hạn.

**Đầu ra:** tính tổng công sức và phần còn lại của ngân sách cho mỗi phương án; đưa ra khuyến nghị có điều kiện; nêu 2 bằng chứng cần thêm trước khi cam kết. Giải thích vì sao phương án tốn ít công sức hơn chưa chắc giao sớm hơn và các số này chưa phải tiền lãi.

### Bài 4. Tổng hợp quyết định sau kiểm chứng

Tiếp tục tình huống An Phát ở mục 7. Sau một tuần kiểm chứng, nhóm có thêm dữ kiện giả định:

- Người quyết định của An Phát xác nhận kiểm soát phê duyệt là điều kiện cần để gia hạn, nhưng gia hạn còn phụ thuộc phê duyệt ngân sách.
- Cấu hình hiện tại đáp ứng hai trong ba tiêu chí. Tiêu chí còn thiếu là ghi lại việc duyệt của vai trò thứ hai trước khi hoàn tất thao tác.
- Một giải pháp dùng chung để bổ sung tiêu chí còn thiếu được ước lượng thêm 3 tuần-kỹ-thuật, chưa gồm 1 tuần triển khai và hướng dẫn cho An Phát.
- Hai khách hàng mục tiêu khác xác nhận gặp cùng vấn đề; chưa thử bản mẫu với họ.
- Đã sử dụng 1 tuần-kỹ-thuật cho kiểm chứng, nên năng lực còn lại của kỳ là 11 tuần-kỹ-thuật. Trong đó hạng mục độ tin cậy vẫn cần 4 tuần, khởi tạo nhóm vẫn cần 6 tuần và dự phòng vẫn đang giữ 1 tuần.
- Các ước lượng mới không trùng với công việc đã làm trong tuần kiểm chứng.

Hãy chuẩn bị một bản quyết định ngắn gồm:

1. Dữ kiện nào làm thay đổi đánh giá? Điều gì vẫn chưa được chứng minh?
2. Tính tổng nhu cầu nếu giữ mọi công việc và nhận thêm giải pháp dùng chung.
3. Đưa ra ít nhất hai phương án khả thi về năng lực, chỉ rõ công việc bị dời và điều kiện để đáp ứng hạn chót.
4. Khuyến nghị một phương án và nêu người cần phê duyệt.
5. Viết phản hồi cho người phụ trách tài khoản, không tạo cam kết giao hàng chưa được xác nhận.
6. Chọn chỉ số để kiểm tra giá trị sau triển khai và một điều kiện xem lại quyết định.

Hãy tự hoàn thành trước khi đọc phần gợi ý.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án gợi ý cho bài 1–4 sau khi tự hoàn thành</summary>

**Bài 1.** Phiếu tiếp nhận nên ghi:

| Trường | Nội dung gợi ý |
| --- | --- |
| Giải pháp | Xuất mọi dữ liệu ra bảng tính theo đề nghị được chuyển qua kinh doanh |
| Vấn đề | Người sử dụng mất 2 giờ/tuần đối chiếu trạng thái đơn với kế toán; cần xác minh luồng và nguyên nhân |
| Bằng chứng | Lời kể về công việc và ARR 600 triệu; chưa có quan sát quy trình hoặc xác nhận điều kiện mua |
| Điều chưa xác nhận | Phạm vi dữ liệu, quyền xuất, nguồn của hạn thứ Sáu, người quyết định và các điều kiện gia hạn |
| Cam kết | Đã tiếp nhận để xác minh, chưa cam kết giải pháp hay ngày giao |

Ba câu hỏi phù hợp: “Anh chị đối chiếu những trường nào và để ra quyết định gì?”, “Có thể mô tả hoặc cho xem một trường hợp đã ẩn dữ liệu nhạy cảm không?”, “Ai xác nhận hạn cần dùng, căn cứ của hạn đó và điều kiện chấp nhận?”. Chúng kiểm tra công việc, bằng chứng và thẩm quyền thay vì dẫn dắt khách hàng xác nhận một giải pháp có sẵn. ARR không được ghi thành doanh thu chắc chắn do tính năng tạo ra.

**Bài 2.** Trình tự gợi ý:

1. Chuyển nghi vấn truy cập cho đầu mối an toàn theo quy trình; xác nhận họ tiếp nhận và yêu cầu đánh giá phạm vi, không chờ xếp hạng báo cáo mới.
2. PM cùng phụ trách tài khoản tập hợp nguyên văn thư, phạm vi đã trao đổi và lịch sử phê duyệt; chuyển câu hỏi về nghĩa vụ tới người có thẩm quyền.
3. Ghi yêu cầu báo cáo thành mục riêng, xác minh vấn đề và phương án; chưa gộp tính năng mới vào xử lý nghi vấn an toàn.
4. PM tổng hợp ảnh hưởng kế hoạch và các điều đã xác nhận để người có quyền chốt; phụ trách tài khoản chỉ thông báo trạng thái đã thống nhất.

Phản hồi nội bộ 3 câu có thể là: “Mình đã tách nghi vấn truy cập và chuyển đầu mối an toàn đánh giá; báo cáo mới chưa được ưu tiên tự động. PM và bạn cần đối chiếu nguyên văn thư cùng người có quyền xác nhận phạm vi, vì ‘có trong roadmap’ chưa đủ để mình xác nhận ngày giao hoặc nghĩa vụ. PM sẽ gửi cập nhật khi đầu mối an toàn và người xác nhận cam kết phản hồi; nếu các đầu mối chưa có kết luận, mình sẽ cùng bạn chốt một mốc báo trạng thái thay vì hứa giải pháp.” Cách xử lý giữ luồng ứng phó riêng mà không suy diễn rằng đã có sự cố hoặc rằng mọi lời trao đổi đều vô hiệu.

**Bài 3.** Làm riêng: `4 + 0,75 × 4 = 7` tuần-kỹ-thuật, còn `7 − 7 = 0`. Dùng chung: `5,5 + 0,25 × 4 = 6,5`, còn `7 − 6,5 = 0,5`. Cả hai vừa ngân sách theo giả định, nhưng phương án dùng chung thấp hơn 0,5 tuần trên toàn khoảng, dù cần nhiều công sức ban đầu hơn.

Có thể nghiêng về dùng chung **nếu** tiêu chí cốt lõi tái sử dụng được và lịch triển khai đáp ứng nhu cầu; chưa chốt chỉ từ hai tổng số. Cần thêm (1) bằng chứng từ khách hàng mục tiêu khác về tiêu chí chung và (2) lịch có phụ thuộc, người thực hiện và điều kiện nghiệm thu trước gia hạn. Tổng công sức không mô tả thứ tự việc hay nút thắt, nên không chứng minh ngày giao; chưa quy đổi chi phí và giá trị thương mại nên cũng chưa thể gọi phần chênh là lợi nhuận.

**Bài 4.**

Bằng chứng về điều kiện gia hạn đã mạnh hơn và có thêm tín hiệu về giá trị dùng chung. Tuy vậy, chưa chắc ngân sách được duyệt, chưa xác nhận đầy đủ tác dụng với khách hàng khác và chưa chứng minh lịch giao phù hợp mốc gia hạn.

Tổng công sức còn cần nếu nhận tất cả là:

```text
4 độ tin cậy + 6 khởi tạo nhóm + 3 phát triển dùng chung
+ 1 triển khai, hướng dẫn + 1 dự phòng
= 15 tuần-kỹ-thuật

Năng lực còn lại: 11 tuần-kỹ-thuật
Chênh lệch: 15 − 11 = 4 tuần-kỹ-thuật
```

Không được bỏ quên 1 tuần triển khai chỉ vì mã đã hoàn thành. Cũng không cộng lại 1 tuần kiểm chứng đã dùng vào nhu cầu còn lại, vì năng lực 11 tuần đã trừ khoản đó.

Hai phương án có thể đem ra quyết định:

- **Giữ kế hoạch:** 4 tuần độ tin cậy + 6 tuần khởi tạo nhóm + 1 tuần dự phòng = 11. Chưa nhận giải pháp mới trong kỳ; cần nói rõ rủi ro đối với An Phát và thảo luận cách giảm rủi ro trong phạm vi được phép.
- **Ưu tiên giải pháp dùng chung:** 4 tuần độ tin cậy + 3 tuần phát triển + 1 tuần triển khai + 1 tuần dự phòng = 9. Còn 2 tuần chưa phân bổ; hạng mục khởi tạo nhóm 6 tuần được dời. Chỉ chia nhỏ hạng mục khởi tạo nhóm nếu có một phần độc lập thực sự tạo giá trị và được ước lượng lại, không ghi tùy ý rằng “đã làm được một phần ba”.

Phương án thứ hai đáng cân nhắc hơn trước vì bằng chứng đã thay đổi, nhưng không có đáp án bắt buộc chỉ từ bảng công sức. Cần người có quyền thay đổi ưu tiên chấp nhận việc dời mục tiêu khởi tạo nhóm. Nhóm kỹ thuật phải kiểm tra phụ thuộc và lịch triển khai trước bất kỳ cam kết nào về mốc gia hạn. Nếu phần 3 tuần không khả thi về lịch, một phương án vừa ngân sách công sức vẫn có thể không đáp ứng thời điểm cần thiết.

Một phản hồi nội bộ phù hợp:

> Đã xác nhận đây là điều kiện cần đối với An Phát và có thêm hai khách hàng gặp cùng vấn đề. Phương án dùng chung hiện cần thêm 4 tuần-kỹ-thuật gồm triển khai, nhưng kế hoạch còn lại chỉ dư 1 tuần dự phòng và không thể nhận tất cả. Mình đề xuất đưa lựa chọn dời hạng mục khởi tạo nhóm cho người có thẩm quyền chốt. Đội kỹ thuật đang cần xác nhận lịch và phụ thuộc; trước khi có quyết định đó, chúng ta chưa cam kết ngày cung cấp với khách hàng.

Chỉ số sau triển khai nên gắn với vấn đề: tỷ lệ giao dịch thuộc phạm vi có đủ hai lượt duyệt trước khi hoàn tất, thời gian đối chiếu, lỗi quy trình và mức sử dụng ở nhóm đủ điều kiện. Gia hạn là một kết quả thương mại cần theo dõi riêng. Có thể đặt mốc xem lại nếu không có sử dụng thực tế hoặc công sức hỗ trợ vượt giới hạn đã được phê duyệt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nhiều phiếu yêu cầu từ cùng một tài khoản chưa chứng minh nhu cầu phổ biến trong phân khúc?
2. “Đã tiếp nhận”, “đã ưu tiên” và “đã cam kết giao” khác nhau ở điều gì?
3. Tại sao cần tìm bằng chứng có thể thay đổi quyết định trước khi đầu tư thiết kế chi tiết?
4. Một khách hàng đồng ý trả toàn bộ phí phát triển có loại bỏ chi phí cơ hội không? Vì sao?
5. Khi một bên tiếp tục thúc giục nhưng không có thông tin mới, PM nên làm gì thay vì tự động mở lại quyết định?
6. Khách hàng gia hạn sau khi phát hành có đủ để kết luận tính năng giữ được khách hàng không? Cần nhìn thêm điều gì?

<details>
<summary>Mở đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Các phiếu có thể trùng người, trùng công việc và cùng một điều kiện tổ chức. Cần đếm tài khoản hoặc nhóm phù hợp độc lập và so sánh cơ chế tạo nhu cầu, thay vì coi số phiếu là phạm vi thị trường.
2. Tiếp nhận chỉ xác nhận theo dõi; ưu tiên là quyết định đầu tư trong một phạm vi; cam kết giao cần phạm vi, quyền phê duyệt và điều kiện giao cụ thể. Đổi nhãn sai làm người nhận tưởng đã có lời hứa trong khi năng lực chưa được xác nhận.
3. Một câu trả lời về điều kiện mua hoặc thử cấu hình có thể loại bỏ nhu cầu xây mới. Kiểm tra giả thuyết có sức thay đổi lựa chọn trước giúp tránh tốn công hoàn thiện giải pháp cho một vấn đề chưa chắc tồn tại.
4. Không. Phí có thể bù một phần chi phí tiền nhưng không tự tạo chuyên gia, thời gian kiểm thử hoặc năng lực hỗ trợ; hạng mục khác vẫn có thể bị dời và hướng sản phẩm vẫn bị thay đổi.
5. Nhắc lại quyết định, lý do và mốc cập nhật đã thống nhất; hỏi có dữ kiện mới nào về nhu cầu, nghĩa vụ hay phương án không. Chỉ đưa tới đúng người có quyền để xem lại khi có căn cứ hoặc tới mốc đã chốt, không dùng mức độ gây sức ép làm điểm ưu tiên.
6. Chưa đủ vì gia hạn còn chịu tác động của giá, ngân sách và quan hệ. Cần xem mức sử dụng ở nhóm đủ điều kiện, tiêu chí công việc có đạt không, phản hồi người quyết định và các yếu tố thay đổi khác; đó là cách kiểm tra giả thuyết đóng góp chứ không khẳng định quan hệ nhân quả từ một sự kiện.

</details>

## Checklist nghiệm thu

- [ ] Phiếu yêu cầu tách người mua, người dùng và người có quyền quyết định; có một chủ sở hữu theo dõi.
- [ ] Vấn đề được mô tả bằng công việc và hậu quả; giải pháp khách hàng đề nghị không bị coi là lựa chọn duy nhất.
- [ ] Mỗi dữ kiện quan trọng có nguồn, thời điểm và nhãn đã xác nhận/chưa xác nhận; không đếm phiếu trùng như khách hàng độc lập.
- [ ] Hạn chót có căn cứ và cam kết hiện hữu được đúng người xác minh trước khi thông báo nghĩa vụ hoặc ngày giao.
- [ ] Giá trị thương mại phân biệt ARR hiện có, điều kiện gia hạn và giá trị tăng thêm; các phương án dùng cùng khoảng so sánh.
- [ ] Ước lượng bao gồm triển khai, hỗ trợ, duy trì và đường thoát; ngân sách công sức được tách khỏi lịch có phụ thuộc.
- [ ] Có ít nhất hai phương án khả thi và phương án giữ nguyên hiện trạng; chỉ rõ công việc bị dời và nguồn dự phòng.
- [ ] Có người chốt quyết định, giới hạn thẩm quyền và người được phép truyền đạt; phản hồi không vượt trạng thái đã phê duyệt.
- [ ] Nhánh nghĩa vụ, sự cố hoặc nghi vấn an toàn được chuyển đúng quy trình; dữ liệu khách hàng chỉ được dùng trong phạm vi cần thiết.
- [ ] Ngoại lệ hoặc giải pháp tạm thời có phạm vi, chủ sở hữu chi phí, ngày xem lại và điều kiện kết thúc.
- [ ] Chỉ số theo dõi tách kết quả công việc người dùng, thương mại và sức khỏe danh mục; ghi điều kiện mở lại quyết định bằng bằng chứng.

## 11. Tóm tắt nguyên tắc hành động

- Nghe sức ép như tín hiệu cần làm rõ, không như một thứ tự ưu tiên tự động.
- Xác minh vấn đề, người quyết định và nghĩa vụ trước khi hứa giải pháp.
- So sánh nhiều phương án với cùng mục tiêu, thời hạn và cơ sở chi phí.
- Nêu rõ việc phải dời; không giả định nhóm sẽ hấp thụ mọi yêu cầu bằng nỗ lực thêm.
- Cho phép ngoại lệ có chủ sở hữu, giới hạn và điều kiện kết thúc.
- Phản hồi đúng điều đã quyết định, theo dõi giá trị thực tế và mở lại quyết định khi có bằng chứng mới.

PM không bảo vệ sản phẩm bằng cách từ chối mọi yêu cầu lớn. PM bảo vệ chất lượng quyết định: nhu cầu quan trọng được nhìn thấy, đánh đổi được chấp nhận bởi đúng người và cam kết đối với khách hàng nằm trong khả năng thực hiện của tổ chức.

## Tài liệu tham khảo

- [The Scrum Guide 2020 – Product Owner và Product Backlog](https://scrumguides.org/scrum-guide.html)
  Tra cứu trách nhiệm sắp thứ tự công việc và tương tác với các bên liên quan khi tổ chức dùng Scrum; không suy rộng vai trò Product Owner thành mọi quyền phê duyệt thương mại của PM.
- [Atlassian Team Playbook – DACI Decision-Making Framework](https://www.atlassian.com/team-playbook/plays/daci)
  Tra cứu cách phân biệt người dẫn dắt quyết định, người quyết định, người đóng góp và người cần được thông báo; dùng để thiết kế quyền xử lý yêu cầu thay vì đòi đồng thuận tuyệt đối.
- [Intercom – RICE: Simple prioritization for product managers](https://www.intercom.com/blog/rice-simple-prioritization-for-product-managers)
  Tra cứu phạm vi ảnh hưởng, tác động, độ tin cậy và công sức để so sánh ưu tiên nhất quán; điểm số là công cụ hỗ trợ, không thay thế việc xác minh ràng buộc và phê duyệt ngoại lệ.
