# Khảo sát tầm nhìn, chiến lược và mục tiêu của tổ chức

Một yêu cầu chức năng chỉ có ý nghĩa khi giúp tổ chức tiến gần hơn đến kết quả cần đạt. Trước đề nghị “tự động giao phiếu cho người duyệt”, BA cần biết tổ chức đang ưu tiên tốc độ phục vụ, kiểm soát thẩm quyền, khả năng theo dõi hay một kết quả khác. Nếu chưa hiểu định hướng và các đánh đổi, nhóm có thể hoàn thành đúng tính năng nhưng không giải quyết đúng ưu tiên.

Trong chương Bối cảnh kinh doanh của module BUSINESS_ANALYSIS, bài này hướng dẫn khảo sát tầm nhìn, chiến lược và mục tiêu để định hướng phân tích. Kết quả khảo sát sẽ hỗ trợ xác định nhu cầu, chọn phạm vi, mô hình hóa quy trình, đặc tả yêu cầu và đánh giá giá trị sau thay đổi. BA làm rõ và kiểm chứng cách hiểu về định hướng; quyền quyết định chiến lược vẫn thuộc các vai trò được tổ chức giao thẩm quyền.

Sau bài học, bạn có thể:

- Phân biệt tầm nhìn, chiến lược, mục tiêu, chỉ số, chỉ tiêu và sáng kiến.
- Chuẩn bị nguồn thông tin và câu hỏi phù hợp với từng cấp trao đổi.
- Truy vết một đề nghị thay đổi tới mục tiêu tổ chức mà không tạo ra quan hệ giả.
- Ghi rõ bằng chứng, xung đột ưu tiên, giả định và quyết định cần xác nhận.

## 1. Phân biệt các lớp định hướng

Các tổ chức có thể dùng thuật ngữ khác nhau. Khi khảo sát, hãy làm rõ ý nghĩa thực tế thay vì mặc định tên gọi luôn thống nhất.

| Khái niệm | Vai trò trong phân tích | Ví dụ minh họa, chưa phải định hướng đã xác nhận |
|---|---|---|
| Tầm nhìn | Mô tả trạng thái tương lai mà tổ chức hướng tới | Hoạt động nội bộ minh bạch, đáng tin cậy và dễ sử dụng |
| Chiến lược | Các lựa chọn về cách đạt định hướng, bao gồm ưu tiên và đánh đổi | Chuẩn hóa các điểm kiểm soát và cải thiện khả năng theo dõi trước khi mở rộng tự động hóa |
| Mục tiêu | Kết quả cần đạt trong một phạm vi và thời gian xác định | Giảm giao sai cấp đối với phiếu đề nghị chi đủ điều kiện trong giai đoạn được thống nhất |
| Chỉ số | Đại lượng dùng để quan sát kết quả | Tỷ lệ phiếu giao lần đầu sai cấp |
| Chỉ tiêu | Mức mong muốn của chỉ số tại một thời điểm hoặc kỳ đo | Mức tỷ lệ cụ thể do tổ chức xác nhận sau khi có dữ liệu nền |
| Sáng kiến | Một tập hoạt động hoặc thay đổi nhằm đóng góp cho mục tiêu | Cải tiến tiếp nhận, kiểm tra hồ sơ và giao cấp duyệt |
| Yêu cầu | Điều kiện hoặc khả năng cần đáp ứng trong phạm vi giải pháp | Phiếu thiếu chứng từ được trả lại trước khi chọn cấp duyệt |

“Triển khai phần mềm mới” thường mô tả sáng kiến hoặc hướng giải pháp. Nó chưa chỉ ra kết quả kinh doanh. “Có báo cáo” là một đầu ra; cần hỏi người sử dụng báo cáo sẽ quyết định điều gì và kết quả nào cần cải thiện.

Không bắt buộc tạo một chuỗi cấp bậc cứng cho mọi tổ chức. Điều cần làm rõ là: vì sao thay đổi đáng thực hiện, nó đóng góp ra sao và ai xác nhận sự đóng góp đó.

## 2. Khảo sát để trả lời quyết định nào?

Trước khi thu thập tài liệu, hãy xác định cách sử dụng kết quả khảo sát. Một số quyết định thường gặp là:

- Có nên tiếp tục phân tích sáng kiến này không?
- Phạm vi nào cần ưu tiên trong đợt đầu?
- Khi tốc độ và kiểm soát xung đột, nguyên tắc nào phải giữ?
- Cần lựa chọn giữa các phương án theo tiêu chí nào?
- Bằng chứng nào sẽ cho biết thay đổi đã tạo giá trị?

Ví dụ, muốn chọn giữa chuẩn hóa bằng công cụ hiện có và xây chức năng mới, cần biết mức độ vấn đề, khả năng vận hành và ưu tiên tổ chức. Chỉ đọc một câu tầm nhìn sẽ chưa đủ để chọn.

### Xác định ranh giới khảo sát

Ghi rõ đơn vị hoặc nhóm quy trình được khảo sát, khoảng thời gian định hướng, người sử dụng kết quả và phạm vi quyết định. Một mục tiêu của bộ phận không tự trở thành mục tiêu của toàn tổ chức.

Nếu có nhiều cấp định hướng, cần kiểm tra quan hệ và sự khác biệt giữa chúng. Chẳng hạn, bộ phận tiếp nhận có thể ưu tiên giảm tồn đọng, trong khi chủ quy trình ưu tiên hoàn tất đúng thẩm quyền. Hai điều này có thể cùng đúng nhưng cần được phối hợp trong cách đo.

## 3. Chuẩn bị nguồn thông tin và người trao đổi

### 3.1. Lập danh mục nguồn

Nguồn có thể gồm tài liệu định hướng được cung cấp, kế hoạch hoạt động, mục tiêu đã phê duyệt, báo cáo vận hành, bản ghi quyết định và trao đổi với các vai trò liên quan. BA phải sử dụng nguồn được phép tiếp cận trong nhiệm vụ thực tế.

Với mỗi nguồn, nên ghi:

| Thuộc tính | Lý do cần ghi |
|---|---|
| Tên hoặc mã nguồn | Có thể tìm lại và đối chiếu |
| Người sở hữu và phạm vi | Biết nguồn nói cho toàn tổ chức hay một bộ phận |
| Ngày ban hành, kỳ áp dụng hoặc phiên bản | Tránh dùng định hướng đã bị thay thế |
| Trạng thái | Phân biệt bản nháp, đề xuất và nội dung đã được xác nhận |
| Phát biểu liên quan | Giữ đúng nội dung thay vì chỉ tóm thành khẩu hiệu |
| Câu hỏi phát sinh | Chuẩn bị việc xác minh và quyết định tiếp theo |

Một trang trình bày mới nhất chưa chắc thay thế một quyết định còn hiệu lực. Khi các nguồn khác nhau, cần hỏi người sở hữu và người có thẩm quyền, không tự chọn nguồn phù hợp với phương án mình thích.

### 3.2. Chọn người theo loại thông tin cần biết

| Vai trò cần tiếp cận | Nội dung cần làm rõ |
|---|---|
| Người bảo trợ hoặc người có quyền quyết định sáng kiến | Lý do ưu tiên, kết quả mong muốn, phạm vi quyết định và đánh đổi |
| Chủ quy trình | Mục tiêu vận hành, vấn đề toàn hành trình, quy tắc và trách nhiệm |
| Người quản lý bộ phận | Mục tiêu cụ thể, nguồn lực và khác biệt giữa các nhóm |
| Người thực hiện và người sử dụng | Công việc thực tế, tác động và tình huống chưa được phản ánh trong báo cáo |
| Người quản lý dữ liệu hoặc báo cáo | Định nghĩa chỉ số, nguồn, dữ liệu nền và giới hạn phép đo |
| Nhóm thực hiện thay đổi | Khả năng đáp ứng, phụ thuộc và điều kiện triển khai |

Đây là các vai trò gợi ý; không khẳng định mọi tổ chức có cùng cơ cấu. Một người có thể giữ nhiều vai trò. Cần phân biệt quyền quyết định, hiểu biết vận hành và khả năng cung cấp dữ liệu, vì chúng không luôn nằm ở cùng một người.

## 4. Đặt câu hỏi đi từ định hướng đến bằng chứng

### 4.1. Hỏi về trạng thái mong muốn

- Trong khoảng thời gian đang xét, tổ chức muốn điều gì khác đi đối với khách hàng, nhân viên hoặc hoạt động nội bộ?
- Nếu sáng kiến thành công, các bên sẽ quan sát được thay đổi nào?
- Vấn đề hoặc cơ hội nào khiến việc này được ưu tiên lúc này?
- Điều gì xảy ra nếu chưa thực hiện?

Yêu cầu ví dụ cụ thể khi câu trả lời là “hiện đại”, “hiệu quả” hoặc “tối ưu”. Các từ này có thể thể hiện định hướng nhưng chưa đủ làm tiêu chí lựa chọn hoặc nghiệm thu.

### 4.2. Hỏi về lựa chọn và đánh đổi

- Tổ chức đang ưu tiên nhóm nhu cầu hoặc đối tượng nào?
- Điều gì cần giữ ngay cả khi phải chấp nhận công việc mất thêm thời gian?
- Những phương án nào đã được xem xét, vì sao chưa chọn hoặc đã chọn?
- Có phụ thuộc, thời điểm hoặc nguồn lực nào giới hạn lựa chọn?
- Ai có quyền quyết định khi các mục tiêu xung đột?

Chiến lược cần thể hiện lựa chọn. Danh sách “nhanh hơn, rẻ hơn, tốt hơn và nhiều tính năng hơn” chưa cho biết nên làm gì khi không thể đạt tất cả cùng lúc.

### 4.3. Hỏi về mục tiêu và phép đo

- Kết quả cần đạt là gì, cho nhóm nào và trong kỳ nào?
- Chỉ số hiện được định nghĩa như thế nào?
- Dữ liệu nền đến từ đâu, có đầy đủ và so sánh được không?
- Mức mục tiêu do ai xác nhận và dựa trên căn cứ nào?
- Có chỉ số nào giúp nhận ra tác động bất lợi ngoài phần đang cải tiến?

Nếu chưa có dữ liệu nền, kết quả khảo sát có thể là một mục tiêu định hướng cùng kế hoạch đo hiện trạng. Không nên điền một tỷ lệ tùy ý để làm cho mục tiêu có vẻ đo được.

### 4.4. Hỏi về sự đóng góp của sáng kiến

- Cơ chế nào khiến thay đổi dự kiến tạo ra kết quả mong muốn?
- Điều kiện nào phải đúng để cơ chế đó hoạt động?
- Nếu kết quả không xuất hiện, có thể do giải pháp chưa đáp ứng hay do giả thuyết đóng góp ban đầu chưa đúng?
- Có thể kiểm chứng đóng góp ở phạm vi nhỏ trước khi mở rộng không?

Những câu hỏi này giúp tách một quan hệ hợp lý cần kiểm chứng với một lời khẳng định nhân quả chưa có bằng chứng.

## 5. Tổng hợp thành bức tranh có thể xác nhận

### 5.1. Không chỉ chép lại lời nói

BA cần cấu trúc hóa nội dung và chỉ ra những chỗ chưa khớp. Một bản tóm tắt nên phân biệt:

- **Đã xác nhận:** có nguồn hoặc vai trò có thẩm quyền xác nhận cho phạm vi cụ thể.
- **Đề xuất:** nội dung đang được cân nhắc, chưa phải cam kết.
- **Giả thuyết:** cách giải thích hoặc cơ chế đóng góp cần kiểm tra.
- **Câu hỏi mở:** thiếu thông tin hoặc có xung đột cần giải quyết.

Mỗi phát biểu quan trọng cần có nguồn, thời điểm và phạm vi áp dụng. Ghi nhận “mọi người đều đồng ý” chưa đủ nếu không biết ai có quyền xác nhận nội dung đó.

### 5.2. Dùng bản đồ đóng góp đơn giản

```text
Định hướng mong muốn
  → Mục tiêu kết quả
      → Vấn đề hoặc cơ hội cần giải quyết
          → Sáng kiến hoặc phạm vi thay đổi
              → Khả năng và yêu cầu cần đáp ứng
                  → Bằng chứng nghiệm thu và chỉ số đánh giá
```

Mũi tên thể hiện lập luận về đóng góp. Nó không chứng minh mọi yêu cầu trực tiếp tạo ra một kết quả chiến lược. Một yêu cầu ghi nhật ký có thể hỗ trợ khả năng kiểm chứng và đo lường; tác động của nó khác yêu cầu ngăn giao sai cấp.

Nếu không giải thích được quan hệ, cần hỏi lại sự cần thiết hoặc cách diễn đạt của yêu cầu. Nếu một mục tiêu không có sáng kiến hay cách đo nào liên quan, đó có thể là khoảng thiếu cần xử lý.

### 5.3. Ghi cả xung đột và quyết định

Giả sử nhóm tiếp nhận muốn chuyển phiếu ngay để giảm tồn tại chỗ, còn người duyệt muốn chỉ nhận hồ sơ đủ điều kiện. BA cần chỉ ra hai phạm vi tối ưu và tác động toàn hành trình, rồi hỗ trợ người có thẩm quyền quyết định.

Không hòa giải bằng một câu chung như “vừa nhanh vừa đúng” nếu chưa có nguyên tắc áp dụng. Cần nêu điều bắt buộc, kết quả mong muốn và cách theo dõi tác động. Trong tình huống bài học, kiểm tra số tiền và chứng từ trước khi chọn cấp là quy tắc đã cho, không được bỏ để làm đẹp chỉ số tốc độ.

## 6. Ví dụ khảo sát sáng kiến cải tiến phiếu đề nghị chi

### 6.1. Dữ kiện của bài tập

Sử dụng các quy tắc giả lập sau:

1. **Trước tiên kiểm tra số tiền phải là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân không đủ điều kiện.
2. Nếu số tiền hợp lệ nhưng phiếu **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ và đủ chứng từ, **dưới 20.000.000 đồng**, thuộc trưởng bộ phận.
4. Phiếu hợp lệ và đủ chứng từ, **từ 20.000.000 đồng**, thuộc giám đốc.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Bài chưa cung cấp tầm nhìn, chiến lược thực tế hay mức mục tiêu. Mọi phát biểu định hướng trong ví dụ dưới đây là đề xuất để luyện cách khảo sát và cần được xác nhận trong một nhiệm vụ thật.

### 6.2. Từ phát biểu ban đầu đến câu hỏi

Người bảo trợ giả lập nói: “Tôi muốn quy trình minh bạch và nhanh hơn; hãy tự động hóa giao phiếu.”

BA không nên ghi ngay “mục tiêu chiến lược: tự động hóa”. Cần làm rõ:

| Phát biểu | Câu hỏi tiếp theo | Bằng chứng cần tìm |
|---|---|---|
| Minh bạch hơn | Ai cần biết phiếu đang ở đâu, do ai xử lý và vì sao bị trả lại? | Tình huống tra cứu, phản ánh vận hành, trạng thái và dấu vết đang có |
| Nhanh hơn | Nhanh ở khâu duyệt hay toàn hành trình; mốc bắt đầu và kết thúc là gì? | Dấu thời gian và luồng thực tế |
| Tự động giao phiếu | Tự động hóa nhằm giảm sai cấp, giảm thao tác hay cả hai? | Quy tắc phân cấp, số liệu sai cấp và khối lượng thao tác |
| Ưu tiên ngay | Vì sao lúc này; có hạn chế thời gian hoặc phụ thuộc nào? | Kế hoạch, quyết định và người xác nhận ưu tiên |

Kết quả có thể cho thấy nhu cầu trước tiên là chuẩn hóa danh mục chứng từ, hoặc kiểm soát phân cấp, hoặc bổ sung khả năng theo dõi. Chỉ sau khảo sát mới có căn cứ chọn trọng tâm.

### 6.3. Đề xuất mục tiêu và truy vết

Một mô tả dự kiến là: “Cải thiện việc giao đúng cấp và khả năng theo dõi thời gian chờ của phiếu đủ điều kiện, trong phạm vi quy trình được thống nhất.” Cần bổ sung dữ liệu nền, kỳ đo và mức mục tiêu sau khi khảo sát.

| Kết quả mong muốn | Cơ chế đóng góp dự kiến | Nội dung BA cần làm rõ | Bằng chứng |
|---|---|---|---|
| Giảm giao sai cấp | Áp dụng nhất quán điều kiện tiên quyết và ngưỡng tiền | Quy trình, quy tắc, cách xác định người giữ vai trò | Ca biên, nhật ký cấp chuẩn và cấp thực tế |
| Hiểu được nơi phát sinh chờ | Ghi đủ thời điểm và trạng thái phù hợp | Mốc đo, đơn vị phiếu hoặc lượt giao, nguồn dữ liệu | Dữ liệu mẫu và phép tính đối chiếu |
| Giảm công việc bổ sung không cần thiết | Làm rõ yêu cầu hồ sơ và phản hồi | Danh mục chứng từ, lý do trả lại, cách hướng dẫn | Quan sát hồ sơ, số lượt bổ sung và phản hồi người dùng |

Hàng thứ ba là giả thuyết nhu cầu có thể khảo sát, không phải kết luận đã có lỗi hướng dẫn. Cũng chưa có cơ sở khẳng định một ứng dụng mới là phương án tốt nhất.

### 6.4. Định nghĩa chỉ số trước khi đặt chỉ tiêu

Một định nghĩa làm việc cho bài tập:

- **Thời gian chờ lượt giao đầu tiên:** từ thời điểm giao đến thời điểm người được giao bắt đầu xử lý lượt đó, theo thời gian trôi qua. Các lượt chưa bắt đầu phải báo riêng tuổi chờ tại thời điểm quan sát.
- **Tỷ lệ sai cấp khi giao lần đầu:** số phiếu hợp lệ, đủ chứng từ được giao lần đầu khác cấp chuẩn, chia tổng số phiếu hợp lệ, đủ chứng từ đã được giao lần đầu trong cùng tập đo, nhân 100%.

Phiếu sai số tiền hoặc thiếu chứng từ chưa giao không thuộc mẫu số tỷ lệ sai cấp này. Nếu mẫu số bằng 0, báo chưa có dữ liệu để tính. Không coi thời gian chờ ở cấp duyệt là toàn bộ thời gian hoàn tất phiếu.

Để tránh tối ưu cục bộ, có thể khảo sát thêm thời gian toàn hành trình, số lượt bổ sung và nhóm phiếu còn chờ. Việc chọn thêm chỉ số phải có mục đích sử dụng; không tạo một bảng điều khiển quá nhiều số nhưng không hỗ trợ quyết định.

## 7. Thực hành: phân loại phát biểu và chuẩn bị khảo sát

### Đề bài

Bạn phân tích sáng kiến phiếu đề nghị chi của một tổ chức giả lập. Quy tắc nghiệp vụ là các dữ kiện ở phần 6. Những ghi nhận dưới đây được cung cấp để luyện khảo sát; chỉ trạng thái nào được nêu rõ mới coi là đã xác nhận.

| Mã | Ghi nhận ban đầu |
|---|---|
| N01 | Bản nháp định hướng của nhóm dự án ghi: “Hoạt động nội bộ minh bạch và dễ sử dụng” |
| N02 | Người đề xuất nói: “Cứ mua phần mềm mới là thời gian xử lý sẽ giảm” |
| N03 | Chủ quy trình muốn giảm giao sai cấp và theo dõi được thời gian chờ; chưa có dữ liệu nền hoặc chỉ tiêu được xác nhận |
| N04 | Nhóm tiếp nhận đề nghị chuyển tất cả phiếu ngay cho người duyệt để giảm việc tồn tại khâu tiếp nhận |
| N05 | Nhóm dữ liệu có một mẫu gồm bốn phiếu đủ điều kiện đã được giao lần đầu; một phiếu sai cấp; tổng thời gian chờ là 100 phút |
| N06 | Chưa có danh mục chứng từ; chưa biết người có quyền xác nhận mục tiêu cuối cùng |

Trong N05, bốn lượt đều đã có thời điểm bắt đầu xử lý; thời gian chờ dùng định nghĩa ở phần 6. Mẫu chỉ phục vụ luyện tính, chưa đại diện cho một kỳ vận hành.

Hãy thực hiện:

1. Phân loại N01–N06: định hướng, đề xuất giải pháp, kết quả mong muốn, dữ kiện mẫu hoặc câu hỏi mở. Một ghi nhận có thể chứa nhiều loại.
2. Nêu ít nhất sáu câu hỏi khảo sát, với người hoặc vai trò cần trao đổi và bằng chứng cần có.
3. Viết một mục tiêu dự kiến mà không tự tạo chỉ tiêu hay thời hạn đã được chấp thuận.
4. Truy vết từ mục tiêu đó tới hai nhóm yêu cầu và cách đánh giá.
5. Tính hai chỉ số của N05, nêu giới hạn sử dụng.
6. Giải thích cách xử lý đề nghị N04 theo quy tắc và mục tiêu toàn hành trình.

### Tự đối chiếu: phân loại và câu hỏi

| Ghi nhận | Cách hiểu phù hợp |
|---|---|
| N01 | Phát biểu định hướng ở trạng thái bản nháp, chưa đủ cơ sở gọi là tầm nhìn đã được tổ chức xác nhận |
| N02 | Đề xuất giải pháp kèm giả thuyết nhân quả chưa được kiểm chứng |
| N03 | Kết quả mong muốn và nhu cầu đo; mục tiêu định lượng còn chưa hoàn chỉnh |
| N04 | Đề xuất thay đổi có nguy cơ tối ưu riêng khâu tiếp nhận, đồng thời xung đột quy tắc đã cho |
| N05 | Dữ kiện của một mẫu có phạm vi rõ, không phải mục tiêu hay chỉ tiêu |
| N06 | Các câu hỏi mở về nội dung nghiệp vụ và thẩm quyền xác nhận |

Một bộ câu hỏi phù hợp gồm:

- Với người bảo trợ: sáng kiến phục vụ ưu tiên nào, ở phạm vi nào và ai xác nhận ưu tiên đó?
- Với chủ quy trình: “minh bạch” nghĩa là ai biết thông tin gì để thực hiện việc gì?
- Với chủ quy trình và người sử dụng: chờ ở khâu nào đang gây tác động, có tình huống cụ thể nào?
- Với người quản lý dữ liệu: mẫu N05 được chọn ra sao, có nhóm nào bị loại và có dữ liệu toàn kỳ không?
- Với người xác nhận quy tắc: danh mục chứng từ do ai sở hữu và điều kiện đủ hồ sơ là gì?
- Với người có thẩm quyền mục tiêu: kỳ đo và mức mục tiêu sẽ được thống nhất dựa trên dữ liệu nào?
- Với nhóm thực hiện: phương án dùng công cụ hiện có đáp ứng được đến đâu, cần thay đổi gì nếu tự động hóa?

Câu hỏi nên dẫn tới nguồn, tình huống hoặc quyết định, thay vì chỉ hỏi người tham gia có đồng ý rằng quy trình cần tốt hơn không.

### Tự đối chiếu: mục tiêu và đóng góp

Một mục tiêu dự kiến có thể là:

> Cải thiện việc giao đúng cấp đối với phiếu hợp lệ, đủ chứng từ và làm rõ thời gian chờ tại cấp duyệt trong phạm vi sáng kiến; dữ liệu nền, kỳ đo và mức mục tiêu cần được người có thẩm quyền xác nhận.

Hai nhóm yêu cầu đóng góp là: thực hiện đúng thứ tự kiểm tra và phân cấp; ghi nhận cấp giao cùng dấu thời gian đủ để đối soát. Nhóm thứ nhất được kiểm tra bằng tình huống và giao dịch thực tế; nhóm thứ hai được kiểm tra bằng dữ liệu mẫu, tính đầy đủ và khả năng tính lại chỉ số.

Cần nêu đây là cách đóng góp dự kiến. Không khẳng định mọi phần của phần mềm đều trực tiếp giúp giảm thời gian chờ nếu chưa có lập luận và bằng chứng.

### Tự đối chiếu: chỉ số và quyết định

```text
Thời gian chờ trung bình của mẫu = 100 / 4 = 25 phút
Tỷ lệ sai cấp khi giao lần đầu = 1 / 4 × 100% = 25%
```

Hai con số mô tả bốn phiếu trong mẫu. Chưa đủ cơ sở coi là dữ liệu nền của toàn tổ chức, đặt chỉ tiêu từ đó hoặc kết luận một phương án sẽ cải thiện bao nhiêu. Cần kiểm tra cách chọn mẫu, kỳ đo, tính đầy đủ và sự phù hợp với phạm vi mục tiêu.

N04 không thể áp dụng nguyên trạng: phiếu sai số tiền chưa được chuyển duyệt; phiếu có số tiền hợp lệ nhưng thiếu chứng từ phải trả lại trước khi chọn cấp. BA nên ghi nhận nhu cầu giảm công việc tồn, làm rõ nguyên nhân và đề xuất cách xử lý phù hợp, như thống nhất hướng dẫn hồ sơ hoặc khả năng kiểm tra đầu vào nếu có căn cứ.

Không dùng việc chuyển tồn đọng sang người duyệt làm bằng chứng rằng toàn quy trình đã tốt hơn. Người có quyền quyết định cần được cung cấp tác động và các lựa chọn, trong khi quy tắc đang áp dụng vẫn phải được giữ nhất quán.

## 8. Kết quả khảo sát nên bàn giao những gì?

Một gói kết quả gọn có thể gồm:

- Bản mô tả định hướng và mục tiêu, ghi rõ trạng thái xác nhận, phạm vi và thời gian áp dụng.
- Bản đồ liên hệ giữa mục tiêu, vấn đề, sáng kiến và nhóm yêu cầu dự kiến.
- Danh mục chỉ số với định nghĩa, dữ liệu nền đã có hoặc kế hoạch bổ sung.
- Danh sách nguồn cùng các khác biệt giữa tài liệu và thực tế được ghi nhận.
- Câu hỏi mở, xung đột ưu tiên và quyết định cần có, kèm vai trò phụ trách.
- Bản ghi rà soát thể hiện ai xác nhận nội dung nào và phần nào còn điều kiện.

Không cần nhiều tệp nếu một cấu trúc chung đã phục vụ được người đọc. Điều kiện chất lượng là người sử dụng hiểu sáng kiến đang đóng góp vào đâu, căn cứ nào hỗ trợ và điều gì còn chưa được xác nhận.

## 9. Tự kiểm tra trước khi dùng định hướng để phân tích yêu cầu

- Đã phân biệt định hướng, mục tiêu kết quả và đề xuất giải pháp chưa?
- Nguồn có đúng phạm vi, còn áp dụng và có trạng thái rõ không?
- Có người hoặc vai trò xác nhận mục tiêu và giải quyết xung đột không?
- Chỉ số có định nghĩa trước khi chọn mức chỉ tiêu không?
- Có thể giải thích cơ chế đóng góp của sáng kiến, cùng các giả định cần kiểm tra không?
- Có nguy cơ cải thiện một khâu nhưng chuyển công việc hoặc độ trễ sang nơi khác không?
- Phần chưa biết đã có cách xử lý trước quyết định tiếp theo chưa?

Khi các nội dung này rõ, BA có căn cứ để chọn phạm vi, ưu tiên câu hỏi khảo sát, đánh giá phương án và thiết kế bằng chứng nghiệm thu. Định hướng tổ chức khi đó trở thành cơ sở dùng được cho công việc phân tích, thay vì chỉ là câu mở đầu trong tài liệu.