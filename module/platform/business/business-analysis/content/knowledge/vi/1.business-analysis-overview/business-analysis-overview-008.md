# Vòng đời phân tích từ khám phá nhu cầu đến đánh giá sau triển khai

Công việc BA không kết thúc khi tài liệu yêu cầu được chấp thuận. Yêu cầu có thể đúng nhưng giải pháp được triển khai sai; giải pháp có thể đúng nhưng người dùng chưa sẵn sàng; người dùng có thể sử dụng tốt nhưng kết quả kinh doanh vẫn chưa đạt. Vì vậy, phân tích nghiệp vụ cần đi từ lý do thay đổi đến bằng chứng cho thấy thay đổi tạo ra giá trị.

Vòng đời phân tích là cách tổ chức những câu hỏi, hoạt động và quyết định đó. Nó không bắt buộc dự án phải đi qua một chuỗi giai đoạn cứng nhắc. Trong thực tế, BA thường quay lại kiểm tra nhu cầu khi có dữ liệu mới, điều chỉnh yêu cầu khi thử nghiệm và tiếp tục đánh giá sau khi giải pháp đã vận hành.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích các nhóm hoạt động từ khám phá nhu cầu đến đánh giá sau triển khai.
- Xác định câu hỏi, bằng chứng và quyết định cần có ở từng giai đoạn.
- Phân biệt nghiệm thu đầu ra, đưa vào sử dụng và đánh giá kết quả nghiệp vụ.
- Lập kế hoạch đo lường từ đầu thay vì chờ triển khai xong mới tìm dữ liệu.
- Xử lý thay đổi yêu cầu bằng phân tích tác động và cập nhật những nội dung liên quan.

## 1. Nhìn vòng đời như một chuỗi học hỏi và ra quyết định

```mermaid
flowchart LR
    A[Khám phá nhu cầu] --> B[Phân tích hiện trạng]
    B --> C[Xác định kết quả và phạm vi]
    C --> D[So sánh phương án]
    D --> E[Làm rõ yêu cầu]
    E --> F[Hỗ trợ hiện thực hóa]
    F --> G[Nghiệm thu và sẵn sàng vận hành]
    G --> H[Theo dõi sau triển khai]
    H --> I[Đánh giá giá trị]
    I --> A
    F --> E
    E --> B
```

Mỗi mũi tên thể hiện sự liên hệ giữa các hoạt động, không phải quy định chỉ được làm việc bên phải sau khi hoàn thành mọi tài liệu bên trái. Một nhóm có thể phân tích sâu một phần nhỏ, thử nghiệm sớm rồi dùng phản hồi để điều chỉnh phần tiếp theo.

Ví dụ, khi xây luồng phân cấp duyệt, nhóm phát hiện người dùng hiểu khác nhau về “đủ chứng từ”. BA cần quay lại làm rõ quy tắc và cách vận hành, dù nhóm đã bước vào phát triển. Việc quay lại có ích nếu nó giúp giảm một bất định thực sự; không phải cứ sửa tài liệu nhiều lần là phân tích tốt.

Vòng đời phân tích cũng không đồng nhất với vòng đời dự án. Dự án có thể kết thúc sau bàn giao, còn việc theo dõi kết quả cần tiếp tục trong vận hành. Ngược lại, một hoạt động phân tích có thể dừng sớm khi bằng chứng cho thấy không nên đầu tư thay đổi đã đề xuất.

## 2. Khung làm việc cho từng giai đoạn

| Giai đoạn | Câu hỏi chính | Bằng chứng hoặc đầu ra hữu ích | Quyết định cần hỗ trợ |
|---|---|---|---|
| Khám phá nhu cầu | Ai cần thay đổi, vì sao và để đạt điều gì? | Phát biểu nhu cầu, bên liên quan, dữ kiện ban đầu, giả định. | Có đáng tiếp tục khảo sát không? |
| Phân tích hiện trạng | Hoạt động hiện tại diễn ra thế nào, vấn đề ở đâu? | Quy trình hiện tại, quy tắc đang dùng, dữ liệu, điểm đau, nguyên nhân cần kiểm chứng. | Đang giải quyết đúng vấn đề chưa? |
| Xác định kết quả và phạm vi | Thành công nghĩa là gì, phần nào thuộc thay đổi? | Mục tiêu đo được, mức nền, giới hạn, phạm vi, kế hoạch đo. | Cùng thống nhất mục tiêu và giới hạn nào? |
| So sánh phương án | Có những cách nào đáp ứng nhu cầu? | Phương án, mức đáp ứng, chi phí, phụ thuộc, rủi ro và giả định. | Chọn, thử nghiệm hay loại phương án nào? |
| Làm rõ yêu cầu | Giải pháp cần có hành vi và điều kiện gì? | Yêu cầu, quy tắc, dữ liệu, tiêu chí chấp nhận, truy vết. | Đủ rõ để thực hiện và kiểm tra chưa? |
| Hỗ trợ hiện thực hóa | Khi xây dựng có phát sinh cách hiểu hoặc giới hạn mới không? | Quyết định làm rõ, kết quả thử, phân tích tác động thay đổi. | Điều chỉnh thế nào mà vẫn giữ mục tiêu và ràng buộc? |
| Nghiệm thu và chuẩn bị vận hành | Giải pháp có đáp ứng yêu cầu và người dùng đã sẵn sàng chưa? | Bằng chứng nghiệm thu, hướng dẫn, phân công, dữ liệu và kế hoạch chuyển đổi. | Có đủ điều kiện đưa vào sử dụng không? |
| Theo dõi và đánh giá | Thay đổi thực tế có tạo kết quả mong muốn không? | Chỉ số vận hành, phản hồi, sai lệch, chi phí thực tế. | Duy trì, điều chỉnh, mở rộng hay dừng phần nào? |

Đầu ra không nhất thiết là các tài liệu tách biệt. Một bảng quy tắc, bản đồ quy trình hoặc danh sách công việc có thể phục vụ nhiều hoạt động. Giá trị của chúng nằm ở câu hỏi được giải quyết và quyết định được hỗ trợ, không nằm ở số trang.

## 3. Tình huống xuyên suốt: cải tiến duyệt phiếu

Dùng dữ liệu giả lập sau để theo dõi toàn bộ vòng đời. Số tiền tính bằng đồng Việt Nam.

1. Trước tiên kiểm tra số tiền phải là **số nguyên dương**.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ, trưởng bộ phận duyệt khi số tiền **dưới 20.000.000 đồng**.
4. Với phiếu hợp lệ và đủ chứng từ, giám đốc duyệt khi số tiền **từ 20.000.000 đồng**.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Đây là quy tắc của tình huống học tập, không phải chính sách mặc định cho mọi tổ chức. Mục tiêu thay đổi là cải thiện việc kiểm tra đầu vào, phân công đúng cấp và theo dõi hàng chờ. Việc hệ thống tự chấp thuận khoản chi không nằm trong phạm vi giả định.

### 3.1. Khám phá: đi từ đề xuất đến nhu cầu

Người đề xuất nói: “Cần làm ứng dụng duyệt phiếu mới”. BA chưa vội chuyển câu này thành danh sách màn hình. Các câu hỏi đầu tiên có thể là:

- Ai đang bị ảnh hưởng và ảnh hưởng như thế nào?
- Phiếu chậm ở bước chuẩn bị, phân công hay xem xét?
- Đã có dữ liệu nào về việc chuyển sai cấp chưa?
- Có yêu cầu bắt buộc về thẩm quyền hoặc chứng từ nào phải giữ?
- Nếu chưa thay hệ thống, có thể cải thiện bằng cách làm rõ quy trình không?

Một phát biểu nhu cầu phù hợp hơn là: “Bộ phận vận hành cần phiếu đủ điều kiện đến đúng thẩm quyền và được xem xét kịp thời, đồng thời ngăn phiếu chưa hợp lệ đi vào hàng duyệt”.

Kết quả giai đoạn này là sự hiểu chung về lý do thay đổi, không phải cam kết rằng xây ứng dụng mới chắc chắn giải quyết được vấn đề. Nếu đề xuất chưa có bằng chứng, BA ghi rõ dữ kiện còn thiếu và kế hoạch khảo sát.

### 3.2. Hiện trạng: quan sát cách làm thật

BA kết hợp trao đổi với người đề nghị, người tiếp nhận, người duyệt và dữ liệu phiếu. Mô tả “quy trình đang được quy định” có thể khác “quy trình đang được làm”. Cả hai đều cần được ghi nhận.

Với từng phiếu mẫu, cần xác định:

- Số tiền, trạng thái chứng từ và các thay đổi liên quan.
- Ai kiểm tra đầu vào, kiểm tra ở thời điểm nào.
- Cấp được phân lần đầu và căn cứ phân cấp.
- Thời điểm giao vào hàng đợi và thời điểm bắt đầu xem xét.
- Các lượt chuyển lại, lý do và dữ liệu chứng minh.

Giả sử có phiếu đúng 20 triệu đồng bị gửi đến trưởng bộ phận. Đây là bằng chứng phân sai so với quy tắc. Chưa thể kết luận ngay nguyên nhân là nhân viên thiếu đào tạo: hướng dẫn, cấu hình và dữ liệu đầu vào đều có thể cần kiểm tra.

Quy trình hiện trạng giúp tìm nơi phát sinh vấn đề; bảng quy tắc giúp phát hiện cách hiểu khác nhau; dữ liệu giúp xác định quy mô. Không dùng riêng lời kể của một người để mô tả toàn bộ tổ chức nếu chưa có đối chiếu.

### 3.3. Kết quả và phạm vi: chuẩn bị đo trước khi thay đổi

Nhóm cần thống nhất cách biết hoạt động đã cải thiện. Trong bài học, dùng hai định nghĩa:

```text
Thời gian chờ ở hàng đợi duyệt =
    Thời điểm bắt đầu xem xét − Thời điểm được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
    Số phiếu đủ điều kiện được phân lần đầu sai cấp
    / Tổng số phiếu đủ điều kiện đã được phân cấp lần đầu
    × 100
```

“Đủ điều kiện” nghĩa là số tiền nguyên dương và đủ chứng từ. Mỗi phiếu trong phạm vi đo được tính một lần theo lần phân cấp đầu tiên. Phiếu đã phân sai rồi sửa lại vẫn được tính là sai ở lần phân đầu tiên. Khi mẫu số bằng 0, tỷ lệ chưa xác định, không trình bày là 0%.

Phiếu thiếu chứng từ hoặc số tiền không hợp lệ không được đưa vào mẫu số sai cấp. Nếu các phiếu đó lọt vào hàng duyệt, ghi nhận riêng lỗi kiểm soát đầu vào. Với phiếu chưa được xem xét, theo dõi số lượng và tuổi hàng chờ tại thời điểm chốt, không coi thời gian chờ của chúng bằng 0.

Trước triển khai, BA cần xác định mức nền, kỳ đo, nguồn dữ liệu, người chịu trách nhiệm và mục tiêu được thống nhất. Ví dụ “thời gian chờ trung bình không quá 60 phút trong đợt thử nghiệm” là một mục tiêu đề xuất; tính phù hợp phải được chủ quy trình xác nhận, không tự suy ra từ ngưỡng tiền.

Phạm vi có thể được mô tả:

| Trong phạm vi tình huống | Cần tách riêng hoặc làm rõ thêm nếu phát sinh |
|---|---|
| Kiểm tra số tiền nguyên dương. | Xác định nguồn tiền hoặc lập ngân sách chi. |
| Trả lại phiếu thiếu chứng từ trước khi phân cấp. | Danh mục chứng từ cho từng loại chi nếu chưa được quy định. |
| Phân trưởng bộ phận hoặc giám đốc theo ngưỡng đã cho. | Ủy quyền khi người duyệt vắng mặt, nhiều cấp phê duyệt liên tiếp. |
| Thu thập dữ liệu đo thời gian chờ, sai cấp. | Tự động giải ngân, hạch toán hoặc quyết định chấp thuận khoản chi. |

Những mục cần làm rõ là câu hỏi quản lý phạm vi, không phải lý do để tự thêm quy tắc vào dữ kiện bài học.

### 3.4. Phương án: kiểm tra khả năng đáp ứng trước khi đầu tư

Nhóm có thể cân nhắc làm rõ hướng dẫn và danh sách kiểm tra, cấu hình công cụ hiện có hoặc bổ sung chức năng mới. So sánh dựa trên cùng nhu cầu và quy tắc, thay vì chọn theo số tính năng được quảng cáo.

Một phương án chỉ phân cấp theo số tiền nhưng không chặn chứng từ thiếu chưa đáp ứng toàn bộ luồng. Một phương án có bảng điều khiển đẹp nhưng thiếu thời điểm bắt đầu xem xét chưa đủ dữ liệu cho phép đo đã chọn.

Các điểm cần phân tích gồm mức đáp ứng, cách khắc phục chênh lệch, chi phí, khả năng vận hành, phụ thuộc và rủi ro. Nếu bất định lớn, có thể thử nghiệm một phần để lấy bằng chứng trước khi mở rộng. Không cần biến mọi lựa chọn thành dự án thay mới toàn bộ hệ thống.

### 3.5. Yêu cầu: đủ rõ để cùng thực hiện và kiểm tra

Quy tắc cần được thể hiện thành hành vi quan sát được. Một bảng đơn giản có thể dùng để cùng xác nhận:

| Điều kiện theo đúng trình tự | Kết quả mong đợi |
|---|---|
| Số tiền không phải số nguyên dương. | Báo đầu vào không hợp lệ, chưa chọn cấp duyệt. |
| Số tiền nguyên dương, thiếu chứng từ. | Trả lại bổ sung, chưa chọn cấp duyệt. |
| Số tiền nguyên dương, đủ chứng từ, dưới 20.000.000. | Chuyển trưởng bộ phận. |
| Số tiền nguyên dương, đủ chứng từ, từ 20.000.000. | Chuyển giám đốc. |

Một số ví dụ chấp nhận quan trọng:

- Số tiền 0, số âm hoặc có phần lẻ đều không hợp lệ; không tự làm tròn phần lẻ để tiếp tục.
- Phiếu 25 triệu đồng thiếu chứng từ phải được trả lại, không chọn giám đốc trước.
- Phiếu 19.999.999 đồng đủ chứng từ đến trưởng bộ phận.
- Phiếu đúng 20.000.000 đồng đủ chứng từ đến giám đốc.

Yêu cầu dữ liệu đo lường cũng phải được đưa vào phạm vi thực hiện: mã phiếu, các thời điểm, cấp phân đầu tiên và dấu vết thay đổi liên quan. Nếu bỏ đến cuối, nhóm có thể không có dữ liệu để đánh giá kết quả.

BA liên kết các yêu cầu với nhu cầu, quy tắc và tiêu chí chấp nhận. Mục đích của truy vết là hiểu tác động thay đổi và tránh bỏ sót, không phải tạo một bảng lớn mà không ai sử dụng.

### 3.6. Hiện thực hóa: tiếp tục làm rõ và quản lý thay đổi

Trong quá trình phát triển hoặc cấu hình, nhóm có thể phát hiện giới hạn công cụ, dữ liệu không như dự kiến hoặc trường hợp chưa được mô tả. BA hỗ trợ làm rõ cùng nghiệp vụ và nhóm thực hiện.

Ví dụ, lập trình viên hỏi: “Có thể chọn người duyệt ngay theo số tiền rồi kiểm tra chứng từ sau không?”. Câu trả lời trong dữ kiện này là không, vì thứ tự kiểm tra là một phần hành vi bắt buộc. Tối ưu thao tác không được làm thay đổi quy tắc mà chưa có quyết định phù hợp.

Nếu xuất hiện đề nghị thay đổi, cần:

1. Ghi rõ nội dung, lý do và người đề nghị.
2. Xác định tác động đến nhu cầu, quy tắc, quy trình, dữ liệu, hệ thống và phép đo.
3. Đưa lựa chọn đến người có thẩm quyền quyết định.
4. Cập nhật yêu cầu, tiêu chí kiểm tra, tài liệu vận hành và kế hoạch liên quan.
5. Thông báo quyết định cho những người đang thực hiện hoặc nghiệm thu.

Không cần mọi sửa câu chữ đều qua một thủ tục nặng. Tuy nhiên, thay đổi ngưỡng tiền hoặc bỏ điều kiện chứng từ khác với làm rõ cách hiển thị thông báo; mức phân tích và thẩm quyền phải tương xứng tác động.

### 3.7. Nghiệm thu và sẵn sàng: kiểm tra cả giải pháp lẫn cách dùng

Nghiệm thu nghiệp vụ kiểm tra giải pháp có đáp ứng yêu cầu đã thống nhất hay không. Người có quyền chấp nhận cần được xác định trước; BA hỗ trợ chuẩn bị tình huống, dữ liệu và đối chiếu bằng chứng.

Một luồng chạy thành công chưa đủ. Cần kiểm tra đầu vào không hợp lệ, thiếu chứng từ, hai phía ngưỡng tiền và đúng ngưỡng. Nếu hệ thống có nhiều kênh nhận dữ liệu, việc kiểm tra phải bao phủ hành vi cần bảo vệ ở các kênh liên quan.

Sẵn sàng đưa vào sử dụng còn cần:

- Người tiếp nhận và người duyệt hiểu cách xử lý, vai trò và trách nhiệm.
- Danh mục chứng từ hoặc hướng dẫn liên quan được xác nhận cho phạm vi vận hành thật.
- Dữ liệu, phân quyền và hàng chờ được chuẩn bị theo kế hoạch.
- Có người tiếp nhận lỗi, hỗ trợ người dùng và giải thích báo cáo.
- Có kế hoạch theo dõi giai đoạn đầu, phương án xử lý sự cố và người quyết định khi cần điều chỉnh.

Giải pháp đạt các kiểm tra chức năng nhưng chưa có người phụ trách vận hành vẫn có thể chưa sẵn sàng sử dụng. Quyết định đưa vào vận hành thuộc cơ chế quản trị được giao; BA cung cấp sự rõ ràng về điều kiện và rủi ro còn lại.

### 3.8. Sau triển khai: kiểm tra kết quả thực tế

Sau khi triển khai, nhóm cần phân biệt:

- **Lỗi giải pháp:** ví dụ phiếu đúng 20 triệu đồng đi sai cấp dù yêu cầu đã rõ.
- **Khoảng trống yêu cầu hoặc quy trình:** ví dụ chưa quy định cách xử lý một loại chứng từ mới.
- **Vấn đề áp dụng:** ví dụ người dùng tiếp tục chuyển phiếu ngoài luồng nên báo cáo thiếu dữ liệu.
- **Giới hạn năng lực vận hành:** ví dụ mọi phiếu đúng cấp nhưng người duyệt không đủ thời gian xử lý.

Những loại này có thể cùng xuất hiện. Phân loại giúp tìm đúng hành động: sửa lỗi, làm rõ quy tắc, hỗ trợ sử dụng hoặc thay đổi cách vận hành.

Đánh giá giá trị cần xem kết quả, chi phí và các tác động không mong muốn. Thời gian chờ giảm nhưng số giờ nhập liệu tăng nhiều có thể làm lợi ích ròng thấp hơn dự kiến. Tỷ lệ sai cấp giảm chưa chứng minh chất lượng quyết định chi tốt hơn nếu chỉ số đó không đo nội dung chấp thuận.

Trước khi dự án kết thúc, cần giao rõ người tiếp tục đo, kỳ xem lại và cách xử lý nếu kết quả không đạt. Đánh giá sau triển khai không nên trở thành một công việc “để sau” mà không có người nhận.

## 4. Duy trì sự liên tục giữa các giai đoạn

BA có thể dùng một chuỗi liên kết nhỏ:

```text
Nhu cầu N01: Xử lý phiếu đủ điều kiện đúng thẩm quyền, kịp thời.
Quy tắc Q01: Kiểm tra số tiền → chứng từ → cấp duyệt.
Yêu cầu Y01: Chỉ phân cấp khi vượt qua hai bước kiểm tra đầu.
Tiêu chí T01: Phiếu 25 triệu thiếu chứng từ bị trả lại, không phân cấp.
Dữ liệu đo D01: Cấp phân lần đầu, thời điểm giao và bắt đầu xem xét.
Kết quả K01: Thời gian chờ và tỷ lệ sai cấp trong phạm vi đã chốt.
```

Nếu Q01 thay đổi, chuỗi giúp xác định yêu cầu, kiểm tra và cách đo nào cần xem lại. Nếu K01 không cải thiện, nhóm có thể lần ngược để tìm xem giải pháp thực thi sai, giả định về nguyên nhân sai hay một yếu tố khác đang chi phối.

Tài liệu phải phản ánh quyết định hiện hành. Nên ghi rõ phiên bản hoặc ngày hiệu lực khi có thay đổi ảnh hưởng cách vận hành và đối chiếu. Không so dữ liệu trước/sau bằng hai định nghĩa chỉ số khác nhau mà không công bố sự khác biệt.

## 5. Những điểm dễ đứt gãy

| Đứt gãy | Dấu hiệu | Cách khắc phục |
|---|---|---|
| Bắt đầu từ chức năng, chưa rõ nhu cầu. | Danh sách màn hình dài nhưng không có kết quả mong muốn. | Làm rõ bên liên quan, vấn đề và bằng chứng trước khi cam kết phạm vi. |
| Đặc tả rời hiện trạng. | Luồng thiết kế đẹp nhưng người dùng vẫn làm ngoài hệ thống. | Quan sát cách làm thật và kiểm tra các giả định vận hành. |
| Quên điều kiện biên. | Chỉ thử phiếu 10 triệu và 30 triệu. | Thêm trường hợp đúng 20 triệu, sát ngưỡng, đầu vào lỗi và thiếu chứng từ. |
| Đo lường bắt đầu quá muộn. | Triển khai xong mới biết không có thời điểm cần thiết. | Đưa nguồn dữ liệu và sự kiện đo vào yêu cầu từ đầu. |
| Đồng nhất nghiệm thu với thành công. | “Đã ký nghiệm thu” được dùng thay kết quả nghiệp vụ. | Đặt lịch và giao người đánh giá sau khi có dữ liệu sử dụng. |
| Không đóng vòng phản hồi. | Báo cáo có số liệu nhưng không dẫn đến quyết định. | So sánh với mục tiêu, giải thích sai lệch và giao hành động tiếp theo. |

## 6. Bài thực hành: theo dấu một thay đổi từ đầu đến cuối

### Đề bài và dữ liệu

Bạn tham gia cải tiến duyệt phiếu theo nguyên vẹn quy tắc ở mục 3. Những sự việc sau xảy ra trong quá trình làm việc:

- **S1:** Người quản lý đề nghị “làm ứng dụng mới” nhưng chưa có số liệu về chậm trễ.
- **S2:** Người xử lý kể rằng phiếu đúng 20 triệu đồng đôi khi được gửi đến trưởng bộ phận.
- **S3:** Nhóm phát hiện công cụ hiện tại có thể phân cấp theo tiền, nhưng chưa biết có chặn thiếu chứng từ trước khi phân cấp hay không.
- **S4:** Nhóm phát triển muốn tự làm tròn số tiền có phần lẻ để tránh báo lỗi.
- **S5:** Chức năng đã qua kiểm tra nhưng người duyệt chưa được hướng dẫn, và chưa có người tiếp nhận phản ánh sau triển khai.
- **S6:** Sau thử nghiệm, thời gian chờ có cải thiện nhưng nhóm chưa biết khối lượng công việc trong hai kỳ có tương đương không.

Dữ liệu giả lập sau dùng để tính chỉ số. Hai kỳ dùng cùng định nghĩa ở mục 3.3. Trong mỗi kỳ có đúng bốn phiếu đủ điều kiện, mỗi phiếu chỉ có một lần phân cấp đầu tiên; cả bốn đã bắt đầu được xem xét. Không có phiếu đang chờ chưa được xem xét trong bộ dữ liệu bài tập. Mã ở hai kỳ là các phiếu độc lập.

| Kỳ | Mã phiếu | Thời gian chờ (phút) | Phân cấp lần đầu đúng? |
|---|---|---:|---|
| Trước thay đổi | B01 | 60 | Có |
| Trước thay đổi | B02 | 120 | Không |
| Trước thay đổi | B03 | 180 | Có |
| Trước thay đổi | B04 | 240 | Có |
| Sau thay đổi | A01 | 30 | Có |
| Sau thay đổi | A02 | 45 | Có |
| Sau thay đổi | A03 | 60 | Có |
| Sau thay đổi | A04 | 105 | Có |

Thực hiện:

1. Với S1–S6, xác định nhóm hoạt động phân tích liên quan và hành động tiếp theo. Có thể cần quay lại một giai đoạn trước.
2. Viết ba câu hỏi cần trả lời trước khi cam kết xây mới.
3. Viết một tiêu chí chấp nhận để bảo vệ trình tự kiểm tra chứng từ, một tiêu chí cho đúng ngưỡng tiền.
4. Tính thời gian chờ trung bình và tỷ lệ sai cấp của mỗi kỳ.
5. Viết nhận xét sau triển khai gồm điều quan sát được, điều chưa thể kết luận và quyết định cần xem xét tiếp.

Hãy làm xong trước khi đọc phần tự đối chiếu.

### Tự đối chiếu

**1. Giai đoạn và hành động**

| Sự việc | Hoạt động liên quan | Hành động phù hợp |
|---|---|---|
| S1 | Khám phá nhu cầu, xác định mức nền. | Làm rõ bên bị ảnh hưởng, vấn đề, kết quả mong muốn và kế hoạch thu thập bằng chứng. |
| S2 | Phân tích hiện trạng và quy tắc. | Kiểm tra phiếu, xác nhận cách hiểu “từ 20 triệu” và tìm nguyên nhân có bằng chứng. |
| S3 | So sánh phương án. | Kiểm tra khả năng công cụ bằng tình huống cụ thể; ghi chênh lệch, chi phí khắc phục và phụ thuộc. |
| S4 | Làm rõ yêu cầu trong hiện thực hóa. | Đối chiếu quy tắc số nguyên dương; không tự làm tròn. Cập nhật giải thích và kiểm tra nếu đang hiểu sai. |
| S5 | Nghiệm thu và chuẩn bị vận hành. | Bổ sung hướng dẫn, phân công hỗ trợ và trách nhiệm theo dõi; đưa điều kiện còn thiếu vào quyết định triển khai. |
| S6 | Đánh giá sau triển khai. | Kiểm tra tính so sánh của hai kỳ và yếu tố ảnh hưởng trước khi kết luận về đóng góp của thay đổi. |

Không cần ép mỗi sự việc chỉ thuộc một giai đoạn. S2 có thể dẫn đến sửa yêu cầu, S3 có thể yêu cầu quay lại phạm vi, còn S6 có thể mở một vòng khám phá mới.

**2. Các câu hỏi trước khi xây mới**

Có thể hỏi: chậm trễ chủ yếu nằm ở đâu; dữ liệu hiện tại chứng minh quy mô vấn đề thế nào; công cụ và quy trình hiện có có thể đáp ứng bằng điều chỉnh nhỏ không. Những câu hỏi khác cũng phù hợp nếu giúp kiểm tra nhu cầu, nguyên nhân hoặc tính khả thi.

**3. Tiêu chí chấp nhận**

- Với phiếu 25.000.000 đồng thiếu chứng từ, hệ thống trả lại để bổ sung và chưa phân công đến cấp duyệt.
- Với phiếu đúng 20.000.000 đồng, số tiền hợp lệ và đủ chứng từ, hệ thống phân đến giám đốc.

Đồng thời cần có các kiểm tra số tiền không hợp lệ trong bộ tiêu chí đầy đủ. Hai tiêu chí trên không thay thế toàn bộ việc nghiệm thu.

**4. Kết quả tính**

```text
Trước thay đổi:
  Thời gian chờ trung bình = (60 + 120 + 180 + 240) / 4 = 150 phút
  Tỷ lệ sai cấp = 1 / 4 × 100 = 25%

Sau thay đổi:
  Thời gian chờ trung bình = (30 + 45 + 60 + 105) / 4 = 60 phút
  Tỷ lệ sai cấp = 0 / 4 × 100 = 0%

Chênh lệch thời gian chờ trung bình = 150 − 60 = giảm 90 phút
Mức giảm tương đối = 90 / 150 × 100 = 60%
Chênh lệch tỷ lệ sai cấp = giảm 25 điểm phần trăm
```

Giảm từ 25% xuống 0% là giảm 25 điểm phần trăm, không gọi là giảm 25% tương đối. Nếu chỉ nói “không có lỗi”, cần kèm mẫu số: không quan sát thấy sai cấp trong bốn phiếu sau thay đổi.

**5. Nhận xét có giới hạn phù hợp**

Trong bộ dữ liệu giả lập, thời gian chờ trung bình giảm từ 150 xuống 60 phút; tỷ lệ sai cấp giảm từ 25% xuống 0%, mỗi kỳ có bốn phiếu. Đây là cải thiện quan sát được trong mẫu, chưa chứng minh kết quả bền vững hoặc toàn bộ mức cải thiện do giải pháp mới tạo ra.

Cần kiểm tra khối lượng, cơ cấu phiếu, lịch làm việc, năng lực người duyệt và tính nhất quán của nguồn dữ liệu. Mẫu nhỏ chưa đủ để khẳng định sẽ không còn phân sai cấp. Có thể tiếp tục theo dõi kỳ đã thống nhất, đối chiếu điều kiện đầu vào và xem phản hồi vận hành trước khi quyết định mở rộng.

Nếu kết quả đạt mục tiêu nhưng công sức xử lý tăng nhiều, cần đưa chi phí đó vào đánh giá giá trị. Nếu kết quả chưa đạt, dùng dữ liệu để xác định phần cần điều chỉnh thay vì mặc định phải xây thêm chức năng. Vòng đời phân tích tiếp tục bằng những câu hỏi được rút ra từ hoạt động thực tế.