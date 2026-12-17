# Lựa chọn kỹ thuật phân tích phù hợp với câu hỏi cần giải đáp

BA không chọn một kỹ thuật chỉ vì nhóm quen dùng hoặc vì nó tạo ra tài liệu đẹp. Cần bắt đầu từ **câu hỏi đang ngăn một quyết định**, xác định bằng chứng cần có, rồi chọn cách thu thập, phân tích hoặc kiểm tra bằng chứng đó. Một bài toán thường cần một chuỗi kỹ thuật bổ sung cho nhau; mỗi kỹ thuật phải có mục đích rõ.

Trong module BUSINESS_ANALYSIS, bạn sẽ dùng khảo sát nhu cầu, BPMN, Fit-Gap, DMN, đặc tả và nghiệm thu yêu cầu, SQL đối soát, đánh giá nhà cung cấp và đo giá trị sau thay đổi. Bài này giúp xác định khi nào từng cách làm phù hợp, giới hạn của nó và cách kết hợp mà không tạo thêm công việc không phục vụ quyết định.

Sau bài học, bạn có thể:

- Chuyển yêu cầu mơ hồ thành câu hỏi phân tích có thể hành động.
- Chọn kỹ thuật theo loại bằng chứng, mức chưa chắc chắn và điều kiện thực hiện.
- Giải thích vì sao một kỹ thuật phù hợp, đồng thời nêu điều nó chưa chứng minh được.
- Lập một kế hoạch ngắn có thứ tự, đầu ra, tiêu chí đủ thông tin và phương án điều chỉnh.

## 1. Phân biệt câu hỏi, kỹ thuật và sản phẩm

Ba nội dung này thường bị trộn lẫn:

| Nội dung | Ví dụ |
|---|---|
| Câu hỏi cần giải đáp | Vì sao phiếu thiếu chứng từ vẫn đến người duyệt? |
| Kỹ thuật được chọn | Quan sát thao tác, phỏng vấn theo tình huống và đối chiếu nhật ký |
| Sản phẩm tạo ra | Luồng hiện trạng, bằng chứng trường hợp cụ thể và danh sách điểm chưa thống nhất |

“Vẽ BPMN” là một hoạt động mô hình hóa, chưa nói rõ cần tìm hiểu điều gì. “Cần một báo cáo SQL” mới nêu công cụ và dạng đầu ra. BA phải làm rõ quyết định nào sẽ dùng kết quả: sửa quy trình, xác nhận quy tắc, chọn phương án hay đánh giá hiệu quả.

Một kỹ thuật cũng có thể phục vụ nhiều mục đích. Phỏng vấn có thể làm rõ nhu cầu, xác định quy tắc hoặc kiểm tra cách người dùng hiểu bản mẫu. Cách đặt câu hỏi, lựa chọn người tham gia và tiêu chí kết thúc phải thay đổi theo mục đích đó.

## 2. Bắt đầu bằng một câu hỏi có thể kiểm chứng

Có thể viết câu hỏi theo cấu trúc:

> Cần biết **điều gì**, đối với **đối tượng và phạm vi nào**, để **ai** có thể **quyết định hoặc thực hiện việc gì**?

Ví dụ, chuyển câu “quy trình phiếu chi đang chậm” thành các câu riêng:

- Phiếu chờ lâu ở khâu nào, trong kỳ quan sát nào, để chủ quy trình chọn điểm cải tiến?
- Người đề nghị thiếu chứng từ vì chưa biết yêu cầu hay vì hướng dẫn không nhất quán, để nhóm chọn cách hỗ trợ đầu vào?
- Điều kiện nào cho phép giao cấp duyệt, để phát triển và kiểm thử có cùng kết quả mong muốn?

Ba câu hỏi liên quan nhưng cần bằng chứng khác nhau. Nhật ký có thể chỉ ra khoảng chờ nếu có đủ dấu thời gian; nó chưa giải thích người dùng hiểu hướng dẫn ra sao. Phỏng vấn có thể đưa ra giả thuyết nguyên nhân; lời kể của vài người chưa đo được tỷ lệ sai cấp của cả kỳ.

### Phiếu câu hỏi tối thiểu

Trước khi lên lịch hoạt động, ghi ngắn gọn:

- **Quyết định được hỗ trợ:** kết quả sẽ làm thay đổi lựa chọn nào?
- **Điều đã biết:** nguồn và phạm vi áp dụng của dữ kiện.
- **Điều chưa biết:** câu hỏi cụ thể, không chỉ ghi “cần khảo sát thêm”.
- **Bằng chứng cần có:** lời giải thích, quan sát hành vi, quy tắc được xác nhận hay dữ liệu định lượng?
- **Điều kiện kết thúc:** khi nào thông tin đủ để ra quyết định ở phạm vi hiện tại?

Điều kiện kết thúc không nhất thiết là “hết câu hỏi”. Có thể là quy tắc cốt lõi đã thống nhất, các ngoại lệ ảnh hưởng lớn đã được xử lý và phần chưa biết còn lại có người chịu trách nhiệm cùng cách xử lý rõ ràng.

## 3. Ma trận lựa chọn kỹ thuật

| Câu hỏi chủ đạo | Kỹ thuật phù hợp ban đầu | Bằng chứng hoặc đầu ra | Giới hạn cần nhớ |
|---|---|---|---|
| Vấn đề, nhu cầu hoặc ưu tiên của từng nhóm là gì? | Phỏng vấn, phân tích bên liên quan | Tình huống cụ thể, tác động, mục tiêu và khác biệt quan điểm | Lời kể cần được đối chiếu; người tham gia chưa chắc đại diện cho mọi nhóm |
| Công việc thực tế diễn ra thế nào? | Quan sát, đi qua một hồ sơ thực tế, phân tích tài liệu | Thao tác, bàn giao, ngoại lệ và dấu vết hiện có | Có thể bỏ sót trường hợp hiếm; hành vi có thể thay đổi khi được quan sát |
| Các bên hiểu khác nhau ở điểm nào và cần thống nhất gì? | Hội thảo làm việc có điều phối | Các lựa chọn, điểm thống nhất, quyết định và câu hỏi mở | Sự đồng thuận trong cuộc họp không tự chứng minh đúng hiện trạng hoặc đúng thẩm quyền |
| Vai trò, thứ tự, nhánh và điểm chờ liên hệ ra sao? | Mô hình quy trình, có thể dùng BPMN | Luồng hiện trạng hoặc mong muốn, trách nhiệm và điều kiện chuyển bước | Sơ đồ cần có nguồn; hình thức đúng chưa bảo đảm nội dung đúng |
| Kết quả phụ thuộc những điều kiện nào? | Phân tích quy tắc, bảng quyết định, DMN khi phù hợp | Điều kiện, kết quả, trường hợp biên, chỗ thiếu hoặc chồng lấn | Bảng không thay thế toàn bộ luồng xử lý hoặc trách nhiệm |
| Người dùng có hiểu và sử dụng cách tương tác dự kiến không? | Bản mẫu và thử theo nhiệm vụ | Phản hồi từ thao tác, điểm hiểu sai và thông tin còn thiếu | Bản mẫu chưa chứng minh tích hợp hoạt động hoặc hệ thống xử lý đúng mọi quy tắc |
| Vấn đề có quy mô và phân bố thế nào? | Truy vấn SQL, phân tích dữ liệu và trực quan hóa phù hợp | Số đếm, thời gian, nhóm bất thường và kết quả đối soát | Cần đúng định danh, đơn vị dòng và định nghĩa chỉ số; không tự suy ra nhân quả |
| Giải pháp sẵn có đáp ứng yêu cầu đến đâu? | Fit-Gap dựa trên yêu cầu và bằng chứng | Mức đáp ứng, khoảng thiếu, cách xử lý và chi phí cần xác minh | Không chỉ đếm số tính năng; các khoảng thiếu có mức quan trọng khác nhau |
| Phương án hoặc nhà cung cấp nào nên được chọn? | Phân tích phương án; điều kiện loại trừ rồi đánh giá có trọng số khi phù hợp | Kết quả kiểm tra điều kiện, điểm có căn cứ và các đánh đổi | Điểm số phụ thuộc tiêu chí và bằng chứng; không bù điểm cho điều kiện bắt buộc chưa đạt |
| Giải pháp đáp ứng hành vi đã thống nhất chưa? | Kịch bản, ví dụ cụ thể, tiêu chí nghiệm thu và đối soát | Kết quả mong muốn cùng bằng chứng thực hiện | Danh sách ca kiểm tra không chứng minh mọi tình huống đều được bao phủ |
| Thay đổi đã tạo giá trị gì? | Phân tích chỉ số trước–sau hoặc thiết kế đánh giá phù hợp | Kết quả, phạm vi đo và giới hạn kết luận | Cần xem tính tương đương của các kỳ và những yếu tố thay đổi đồng thời |

Ma trận là điểm xuất phát, không phải bảng chọn tự động. Một câu hỏi có thể cần nhiều hàng. Ngược lại, nếu một sản phẩm đã đủ rõ và được xác nhận bằng bằng chứng phù hợp, không cần tạo thêm một mô hình chỉ để có đủ bộ tài liệu.

## 4. Các tiêu chí để chọn giữa những kỹ thuật khả thi

### 4.1. Loại điều chưa biết

- **Chưa biết ý nghĩa hoặc nhu cầu:** ưu tiên trao đổi sâu và các tình huống cụ thể.
- **Chưa biết công việc thực tế:** quan sát và đối chiếu hồ sơ, thay vì chỉ hỏi quy trình nên diễn ra thế nào.
- **Chưa thống nhất quy tắc:** phân tích điều kiện, ví dụ biên và làm việc với người có thẩm quyền.
- **Chưa biết quy mô:** kiểm tra dữ liệu và cách đo trước khi tổng hợp.
- **Chưa rõ cách sử dụng giải pháp:** thử nhiệm vụ với bản mẫu hoặc cách làm dự kiến.

### 4.2. Chất lượng và khả năng tiếp cận nguồn

Có dữ liệu không đồng nghĩa dữ liệu trả lời được câu hỏi. Nếu nhật ký thiếu thời điểm bắt đầu xử lý, không thể trực tiếp tính thời gian chờ theo định nghĩa cần dùng. Kế hoạch có thể phải bổ sung quan sát hoặc thiết kế thu thập dữ liệu.

Nếu người giữ tri thức quan trọng chưa sẵn có, có thể đọc tài liệu được phép dùng và chuẩn bị câu hỏi trước. Tuy nhiên, không lấy sự thuận tiện của nguồn thay cho quyền xác nhận quy tắc.

### 4.3. Mức độ tác động của sai sót

Câu hỏi ảnh hưởng đến thẩm quyền, tiền hoặc dữ liệu quan trọng thường cần kiểm tra chéo và ví dụ đủ cụ thể. Một cuộc trao đổi chung có thể tạo bản nháp, nhưng chưa đủ để xác nhận toàn bộ hành vi.

Đối với một quyết định dễ điều chỉnh, có thể dùng thử nghiệm nhỏ để học thêm. Với quyết định khó đảo ngược hoặc tác động rộng, cần bằng chứng và rà soát phù hợp trước khi mở rộng. Mức kiểm chứng phải gắn với tình huống thực tế, không áp dụng một thủ tục nặng cho mọi việc.

### 4.4. Thời gian, công sức và phụ thuộc

So sánh tổng công sức tạo và sử dụng kết quả, không chỉ thời gian thực hiện kỹ thuật. Một hội thảo ngắn nhưng thiếu người quyết định có thể dẫn đến nhiều vòng sửa. Một sơ đồ khó đọc có thể làm tăng thời gian rà soát dù được tạo nhanh.

Ưu tiên câu hỏi có khả năng làm thay đổi phạm vi hoặc lựa chọn. Nếu chưa rõ có cần chức năng mới không, làm bản mẫu chi tiết trước khi khảo sát nhu cầu có thể lãng phí.

### 4.5. Khả năng kiểm tra lại kết quả

Kỹ thuật được chọn nên tạo ra dấu vết đủ để người khác hiểu căn cứ: tình huống đã khảo sát, nguồn dữ liệu, quy tắc tính hoặc quyết định được xác nhận. Không cần ghi mọi lời nói, nhưng phải phân biệt phát hiện, giả thuyết và nội dung đã được chấp nhận.

## 5. Kết hợp kỹ thuật theo phụ thuộc

Một chuỗi hợp lý thường đi từ khám phá đến cấu trúc hóa, rồi kiểm tra. Các bước có thể lặp lại khi xuất hiện thông tin mới.

```text
Câu hỏi và quyết định cần hỗ trợ
  → Thu thập bằng chứng phù hợp
  → Cấu trúc hóa bằng mô hình, quy tắc hoặc dữ liệu
  → Kiểm tra bằng tình huống cụ thể và nguồn đối chiếu
  → Ghi quyết định, phần chưa biết và việc tiếp theo
```

### Ví dụ chuỗi cho phiếu đề nghị chi

1. **Phỏng vấn và quan sát:** làm rõ người dùng gặp khó ở đâu và cách phiếu được xử lý thực tế.
2. **Mô hình quy trình:** biểu diễn các bước kiểm tra, nhánh trả lại và trách nhiệm giao cấp.
3. **Bảng quyết định hoặc DMN:** làm rõ kết quả theo điều kiện số tiền và chứng từ.
4. **Ví dụ nghiệm thu:** thử các trường hợp số tiền sai, thiếu chứng từ và đúng ngưỡng.
5. **Phân tích dữ liệu:** đo chờ, đối chiếu cấp giao thực tế với cấp chuẩn và kiểm tra khả năng thu thập dữ liệu.
6. **Rà soát chung:** xử lý khác biệt giữa mô hình, quy tắc, yêu cầu và dữ liệu; ghi rõ nội dung đã xác nhận.

Đây là chuỗi minh họa, không phải thứ tự bắt buộc cho mọi nhiệm vụ. Nếu dữ liệu hiện trạng đã có và đáng tin, có thể phân tích sớm để chọn tình huống phỏng vấn. Nếu quy tắc chưa được xác nhận, truy vấn đối chiếu “sai cấp” chưa có chuẩn để so sánh.

## 6. Ví dụ: chọn kỹ thuật cho điều kiện và phân cấp duyệt

### 6.1. Dữ kiện giả lập bắt buộc

- Trước tiên kiểm tra số tiền phải là **số nguyên dương**.
- Nếu số tiền hợp lệ nhưng thiếu chứng từ, **trả lại để bổ sung trước khi chọn cấp duyệt**.
- Với phiếu hợp lệ và đủ chứng từ, **trưởng bộ phận** duyệt dưới **20.000.000 đồng**.
- Với phiếu hợp lệ và đủ chứng từ, **giám đốc** duyệt từ **20.000.000 đồng**.
- Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Bài chưa cung cấp danh mục chứng từ hoặc vai trò chịu trách nhiệm kiểm tra. Các nội dung này cần được khảo sát, không tự suy ra từ từ “đủ”.

### 6.2. Vì sao cần cả luồng và bảng quyết định?

Mô hình quy trình giúp trả lời **khi nào** kiểm tra và nhánh nào quay lại người đề nghị. Bảng quyết định giúp kiểm tra **điều kiện nào dẫn đến kết quả nào**.

| Điều kiện số tiền | Tình trạng chứng từ | Kết quả tại bước kiểm tra | Chọn cấp duyệt? |
|---|---|---|---|
| Không phải số nguyên dương | Không dùng để quyết định tiếp ở bước này | Báo dữ liệu không hợp lệ | Chưa chọn |
| Số nguyên dương | Thiếu | Trả lại bổ sung | Chưa chọn |
| Số nguyên dương, dưới 20.000.000 | Đủ | Đủ điều kiện giao duyệt | Trưởng bộ phận |
| Số nguyên dương, từ 20.000.000 | Đủ | Đủ điều kiện giao duyệt | Giám đốc |

Bảng này là cách biểu diễn logic, không phải tệp DMN có thể thực thi. Muốn triển khai DMN cần định nghĩa đầu vào, kiểu dữ liệu và cách các quyết định phụ thuộc nhau phù hợp với công cụ. Không nên đưa giá trị số tiền sai trực tiếp vào so sánh ngưỡng rồi mới kiểm tra tính hợp lệ.

Hai câu hỏi kiểm tra khác nhau là:

- “Đủ chứng từ và đúng 20 triệu đồng thì ai duyệt?” — bảng quyết định và ví dụ biên giúp trả lời.
- “Thiếu chứng từ thì có được đi đến bước chọn cấp không?” — cần kiểm tra điều kiện tiên quyết cùng luồng quy trình.

Chỉ phỏng vấn rồi ghi “dưới 20 triệu: trưởng bộ phận; còn lại: giám đốc” sẽ bỏ sót dữ liệu sai và phiếu chưa đủ hồ sơ. Chỉ vẽ một đường chuyển từ người đề nghị sang giám đốc cũng không chứng minh ngưỡng được áp dụng đúng.

### 6.3. Vì sao SQL cần định nghĩa đo trước?

Một định nghĩa làm việc cho bài tập là:

- **Thời gian chờ lượt giao đầu tiên:** thời điểm bắt đầu xử lý trừ thời điểm được giao của lượt đó, tính theo thời gian trôi qua.
- **Tỷ lệ sai cấp khi giao lần đầu:** số phiếu hợp lệ, đủ chứng từ có cấp giao lần đầu khác cấp chuẩn, chia tổng số phiếu hợp lệ, đủ chứng từ đã giao lần đầu trong cùng tập đo, nhân 100%.

Phiếu sai số tiền và phiếu thiếu chứng từ chưa giao không thuộc mẫu số của tỷ lệ sai cấp. Nếu mẫu số bằng 0, báo chưa có dữ liệu để tính. Lượt chưa bắt đầu xử lý chưa có thời gian chờ hoàn tất; cần báo riêng tuổi chờ đến thời điểm quan sát.

SQL có thể tính các chỉ số này khi có mã phiếu ổn định, điều kiện đầu vào, cấp giao thực tế và dấu thời gian phù hợp. Nếu bảng dữ liệu chỉ lưu trạng thái hiện tại mà không có lịch sử giao, truy vấn chưa chắc khôi phục được cấp giao lần đầu.

Chọn SQL vì câu hỏi cần bằng chứng dữ liệu, không vì mọi bài BA đều phải có truy vấn. Chọn phỏng vấn để thống nhất định nghĩa, không dùng lời kể để thay thế phép tính của cả kỳ.

## 7. Các trường hợp dễ chọn sai kỹ thuật

### Dùng khảo sát diện rộng khi khái niệm còn mơ hồ

Hỏi nhiều người “quy trình có thuận tiện không?” có thể cho tỷ lệ hài lòng nhưng chưa giải thích “thuận tiện” là gì. Nên khám phá bằng tình huống cụ thể trước, sau đó mới cân nhắc bảng hỏi nếu cần đo mức phổ biến trong một tập người dùng phù hợp.

### Dùng hội thảo để quyết định mọi thứ

Hội thảo hữu ích khi cần tương tác và giải quyết khác biệt. Nếu các bên chưa có bằng chứng hoặc chưa đọc nội dung, cuộc họp dễ thành tập hợp ý kiến. Có thể gửi câu hỏi, phân tích nguồn và thực hiện phỏng vấn riêng trước để buổi làm việc tập trung vào điểm cần quyết định.

### Dùng bản mẫu để xác nhận quy tắc phía sau

Người dùng bấm được nút “gửi lại” chưa chứng minh hệ thống không xử lý tài chính lặp. Với một đơn hàng 900.000 đồng, hai khoản hoàn 300.000 và 200.000 đồng, trong đó yêu cầu thứ hai gửi trùng, cần làm rõ định danh yêu cầu và đối soát giao dịch. Theo ý định của tình huống, tổng hai khoản hoàn là 500.000 đồng; lần gửi lại không tự tạo khoản hoàn thứ ba. Để xác nhận tiền thực sự đã hoàn, phải có trạng thái giao dịch phù hợp, không chỉ có nhật ký gửi yêu cầu.

### Dùng điểm tổng để bỏ qua điều kiện bắt buộc

Trong bài lựa chọn nhà cung cấp, phải kiểm tra đủ điều kiện trước khi chấm điểm. Một hồ sơ chưa chứng minh đạt điều kiện bắt buộc không được bù bằng giá rẻ hoặc điểm tính năng cao. Bộ ba hồ sơ của bài lựa chọn nhà cung cấp độc lập với hai phương án CRM của bài Fit-Gap; không chuyển kết quả giữa hai bài như thể cùng một tập phương án.

Điểm lựa chọn kỹ thuật ở đây là phân biệt **kiểm tra điều kiện** với **xếp hạng các phương án đã đủ điều kiện**. Tùy câu hỏi mà cần bằng chứng chứng minh điều kiện, bản phân tích khoảng thiếu hoặc bảng đánh giá có trọng số.

### Dùng tổng số dòng để kết luận API đã đối soát đủ

Đối soát sự kiện giao hàng cần theo cặp **mã vận đơn và mã sự kiện**. Số dòng nguồn và đích bằng nhau vẫn có thể che một sự kiện gửi trùng và một sự kiện chưa nhận. Thứ tự nhận cũng có thể khác thứ tự nghiệp vụ. Cần đối chiếu khóa, thời điểm chốt và độ trễ trước khi kết luận thất lạc. Đây là bài toán đối soát dữ liệu kết hợp quy tắc trạng thái, không chỉ là một biểu đồ tổng số bản tin.

## 8. Thực hành: xây một kế hoạch kỹ thuật ngắn

### Đề bài

Bạn có một nhiệm vụ BA nhỏ về phiếu đề nghị chi. Dùng các quy tắc ở phần 6. Nhóm có thể tổ chức các buổi trao đổi ngắn với người đề nghị và người xác nhận quy tắc; có thể xem dữ liệu mẫu nhưng chưa biết nhật ký có đủ dấu thời gian hay không. Danh mục chứng từ chưa được cung cấp.

Nhóm cần giải đáp năm câu hỏi:

| Mã | Câu hỏi cần giải đáp |
|---|---|
| Q1 | Vì sao người đề nghị phải bổ sung hồ sơ nhiều lần? |
| Q2 | Các vai trò và nhánh trả lại cần được thể hiện thế nào trong quy trình mong muốn? |
| Q3 | Kết quả đúng cho dữ liệu sai, thiếu chứng từ và đúng ngưỡng tiền là gì? |
| Q4 | Có thể đo thời gian chờ và tỷ lệ sai cấp từ dữ liệu hiện có không? |
| Q5 | Nhóm phát triển và kiểm thử có cùng cách hiểu về các hành vi chính chưa? |

Dữ liệu mẫu để kiểm tra quy tắc:

| Mã | Số tiền, đồng | Đủ chứng từ |
|---|---:|---|
| P01 | 0 | Có |
| P02 | 1.500,5 | Có |
| P03 | 19.999.999 | Có |
| P04 | 20.000.000 | Có |
| P05 | 25.000.000 | Không |

Dấu phẩy ở P02 là dấu thập phân. Đây là dữ liệu giả lập; chưa có dấu thời gian hay cấp giao thực tế, nên chưa đủ để tính hai chỉ số.

Hãy lập kế hoạch gồm:

1. Với mỗi Q, chọn một kỹ thuật chính và một cách kiểm tra kết quả phù hợp.
2. Nêu đầu ra cụ thể, người cần tham gia và điều kiện đủ thông tin.
3. Sắp xếp thứ tự có xét phụ thuộc; chỉ rõ việc nào có thể làm sớm song song về mặt công việc.
4. Nêu một kỹ thuật bạn chưa chọn và giải thích bằng câu hỏi cần giải đáp.
5. Xác định kết quả mong muốn của P01–P05.
6. Nêu cách điều chỉnh nếu dữ liệu không có thời điểm bắt đầu xử lý.

### Tự đối chiếu: một phương án lựa chọn

| Câu hỏi | Kỹ thuật chính | Kiểm tra chéo và điều kiện đủ |
|---|---|---|
| Q1 | Phỏng vấn theo hồ sơ cụ thể, kết hợp quan sát nếu tiếp cận được | Đối chiếu các lần trả lại và hướng dẫn; có bằng chứng cho nguyên nhân đề xuất hoặc ghi rõ còn là giả thuyết |
| Q2 | Mô hình quy trình, có thể dùng BPMN | Đi qua từng tình huống với các vai trò; nhánh thiếu chứng từ trở về bổ sung trước chọn cấp |
| Q3 | Bảng quyết định và phân tích ví dụ biên | Người có thẩm quyền xác nhận; các P có một kết quả nhất quán, không làm tròn số tiền sai |
| Q4 | Khảo sát cấu trúc dữ liệu, kiểm tra mẫu và truy vấn khi đủ điều kiện | Xác định được khóa, đơn vị dòng, sự kiện, cấp thực tế và mốc thời gian; báo rõ phần chưa đo được |
| Q5 | Rà soát theo kịch bản và tiêu chí nghiệm thu | Phát triển, kiểm thử và nghiệp vụ cùng xác định kết quả mong muốn; các bất đồng quan trọng có quyết định xử lý |

Phỏng vấn Q1 cần người đề nghị có trải nghiệm thực tế; xác nhận Q3 cần người có thẩm quyền với quy tắc, không chỉ người sử dụng cuối. Q4 cần người hiểu nguồn dữ liệu. Q5 cần các vai trò sẽ dùng đặc tả để thực hiện và kiểm tra.

Có thể kiểm tra khả năng dữ liệu từ sớm trong khi chuẩn bị khảo sát. Q2 và Q3 có thể được phát triển qua nhiều vòng và kiểm tra lẫn nhau. Q5 cần bản nháp đủ rõ của quy trình và quy tắc, nhưng không phải đợi toàn bộ tài liệu hoàn thiện mới hỏi phản hồi.

Một bản mẫu giao diện chi tiết chưa phải ưu tiên cho năm câu hỏi này vì chưa có câu hỏi trực tiếp về khả năng sử dụng hoặc bố trí tương tác. Nếu khảo sát phát hiện người dùng hiểu sai cách bổ sung hồ sơ, có thể bổ sung bản mẫu nhỏ và thử theo nhiệm vụ để kiểm tra cách hỗ trợ. Lựa chọn kỹ thuật được cập nhật khi câu hỏi thay đổi.

### Tự đối chiếu: kết quả quy tắc

| Phiếu | Kết quả mong muốn |
|---|---|
| P01 | Số tiền không phải số nguyên dương; chưa chuyển duyệt |
| P02 | Có phần thập phân, không hợp lệ; chưa chuyển duyệt |
| P03 | Hợp lệ, đủ chứng từ; trưởng bộ phận |
| P04 | Hợp lệ, đủ chứng từ; giám đốc |
| P05 | Hợp lệ về số tiền nhưng thiếu chứng từ; trả lại bổ sung trước khi chọn cấp |

Bộ ví dụ kiểm tra được các điểm trọng yếu nhưng chưa bao phủ mọi trường hợp, chẳng hạn thiếu số tiền, số âm hoặc gửi lại sau bổ sung. Cần bổ sung theo câu hỏi và phạm vi nghiệm thu thực tế.

### Tự đối chiếu: dữ liệu thiếu dấu thời gian

Nếu không có thời điểm bắt đầu xử lý, chưa thể tính đúng thời gian chờ theo định nghĩa đã chọn. Có thể tiếp tục kiểm tra tỷ lệ sai cấp nếu các dữ kiện khác đủ, đồng thời:

- Xác định sự kiện hoặc nguồn khác có thể cung cấp mốc bắt đầu xử lý.
- Làm rõ khả năng và thời điểm bổ sung ghi nhận dữ liệu.
- Nếu dùng quan sát mẫu để tìm hiểu hiện trạng, báo rõ phạm vi và giới hạn thay cho số liệu toàn kỳ.
- Nếu đề xuất một chỉ số khác, đặt tên và định nghĩa riêng; không đổi mốc đo rồi vẫn gọi là cùng một chỉ số.

Kết quả phân tích “hiện chưa đo được chỉ số vì thiếu trường dữ liệu” vẫn hữu ích nếu nêu rõ khoảng thiếu và hành động tiếp theo. Bịa một mốc thời gian hoặc mặc định thiếu dữ liệu là bằng 0 sẽ làm quyết định sai.

## 9. Kiểm tra lựa chọn trước khi thực hiện

Với mỗi kỹ thuật dự định dùng, hãy trả lời:

- Nó giải đáp câu hỏi nào và hỗ trợ quyết định nào?
- Nguồn và người tham gia có phù hợp với câu hỏi không?
- Sản phẩm tạo ra có thể được kiểm tra bằng cách nào?
- Điều gì nằm ngoài khả năng chứng minh của kỹ thuật này?
- Có phụ thuộc nào phải xử lý trước hoặc có thể kiểm tra sớm không?
- Khi nào đủ thông tin để dừng, và điều gì sẽ khiến phải đổi cách làm?

Khả năng lựa chọn kỹ thuật thể hiện ở sự khớp giữa câu hỏi, bằng chứng và quyết định. Một chuỗi ngắn có nguồn rõ, kiểm tra được và xử lý đúng phần chưa biết sẽ giúp nhóm tiến xa hơn một bộ tài liệu đầy đủ hình thức nhưng thiếu căn cứ.