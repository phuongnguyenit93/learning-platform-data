# Phân biệt người cung cấp thông tin, người xác nhận và người có quyền ký duyệt

“Đúng rồi”, “tôi đồng ý” và một chữ ký có thể mang những ý nghĩa khác nhau. Một nhân viên xác nhận sơ đồ phản ánh đúng thao tác của mình chưa chắc được quyền chấp nhận yêu cầu cho cả quy trình. Người quản lý ký biên bản tham dự chưa chắc đã phê duyệt phương án trong phụ lục. BA cần hiểu ai đang phát biểu với vai trò nào, về nội dung nào và có quyền đến đâu.

Bài học thuộc chương **Các bên liên quan** của module **BUSINESS_ANALYSIS**. Việc phân biệt ba lớp vai trò này giúp kết quả khảo sát, BPMN, DMN, Fit–Gap, đặc tả, nghiệm thu và đối soát có nguồn rõ ràng. Nó cũng quan trọng khi đánh giá hồ sơ nhà cung cấp, thống nhất trách nhiệm API và kết luận giá trị sau thay đổi.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt cung cấp thông tin, xác nhận một nội dung và phê duyệt theo thẩm quyền.
- Kiểm tra phạm vi của lời xác nhận hoặc chữ ký trước khi dùng làm căn cứ.
- Ghi nhận nội dung, phiên bản, vai trò, điều kiện và hiệu lực của quyết định.
- Xử lý thông tin trái nhau, người duyệt vắng mặt và xác nhận có điều kiện.
- Thiết kế một luồng chuyển từ bằng chứng khảo sát đến quyết định rõ ràng.

## 2. Ba lớp vai trò và ba câu hỏi khác nhau

| Vai trò | Câu hỏi họ giúp trả lời | Đóng góp thường có | Giới hạn phải kiểm tra |
|---|---|---|---|
| Người cung cấp thông tin | Thực tế đang diễn ra thế nào, nhu cầu và ví dụ là gì? | Mô tả công việc, dữ liệu, ngoại lệ và khó khăn. | Họ biết phần nào, nguồn và phạm vi phát biểu là gì? |
| Người xác nhận | Nội dung đã ghi hoặc phân tích có đúng và phù hợp trong phạm vi nào? | Kiểm tra cách hiểu, tính đúng, nhất quán hoặc phù hợp với công việc. | Họ xác nhận điều gì; có thể đại diện cho ai hoặc nội dung nào? |
| Người có quyền ký duyệt | Nội dung hoặc lựa chọn nào được chấp nhận để thực hiện bước tiếp theo? | Quyết định chấp thuận, yêu cầu sửa, từ chối hoặc hoãn. | Quyền đối với đối tượng, phạm vi, điều kiện và thời điểm nào? |

Một người có thể tham gia cả ba lớp. Khi đó cần ghi rõ từng lần họ đang làm gì. Một chuyên gia có thể xác nhận quy tắc nhưng không được duyệt ngân sách; một trưởng kỹ thuật có thể phê duyệt thiết kế kỹ thuật nhưng không được tự thay chính sách nghiệp vụ.

### 2.1. Xác nhận phải đi với đối tượng cụ thể

Không nên dùng một trạng thái “đã xác nhận” cho mọi thứ. Có thể cần các xác nhận riêng:

- Bản ghi phỏng vấn phản ánh đúng nội dung người cung cấp đã nói.
- Mô hình BPMN phản ánh đúng cách phối hợp trong phạm vi đang xem.
- Bảng DMN diễn đạt đúng quy tắc nghiệp vụ có hiệu lực.
- Mẫu dữ liệu có những trường và sự kiện được mô tả.
- Chỉ số phản ánh đúng điều chủ quy trình muốn đánh giá.
- Giao diện cho phép người dùng thực hiện nhiệm vụ được thử.

Mỗi xác nhận có nguồn bằng chứng và người phù hợp khác nhau. Xác nhận giao diện dễ dùng chưa chứng minh dữ liệu đủ; xác nhận dữ liệu đủ chưa chứng minh mục tiêu kinh doanh đã đạt.

### 2.2. Ký duyệt là một hành vi quyết định có phạm vi

Trong bài này, “ký duyệt” được hiểu theo cơ chế làm việc đã được tổ chức thống nhất để ghi nhận quyết định. Không mặc định mọi nội dung phải có chữ ký giấy, cũng không mặc định một tin nhắn ngắn luôn đủ cho mọi loại quyết định.

Cần biết hình thức ghi nhận nào được chấp nhận cho việc đang xét, người nào có quyền và bằng chứng nào phải lưu. Bài học tập trung quản trị công việc BA, không xác định hiệu lực pháp lý của từng hình thức ký.

## 3. Chất lượng thông tin và thẩm quyền là hai chiều khác nhau

Người có nhiều kinh nghiệm có thể cung cấp thông tin rất tốt nhưng chưa có quyền ban hành quy tắc. Người có quyền quyết định có thể cần chuyên gia và dữ liệu hỗ trợ để hiểu đủ hệ quả.

| Tình huống | BA nên dùng thế nào? |
|---|---|
| Người trực tiếp làm việc kể lại một ngoại lệ. | Ghi nguồn, tình huống, bằng chứng và phạm vi; kiểm tra thêm nếu ảnh hưởng yêu cầu. |
| Chuyên gia xác nhận bản mô tả quy tắc. | Ghi đúng nội dung xác nhận; kiểm tra quyền đại diện và nguồn quy tắc. |
| Người đủ quyền chấp thuận khi vẫn còn dữ kiện mâu thuẫn. | Trình rõ bất đồng và rủi ro; lưu điều kiện quyết định và phần cần xử lý. |
| Người có chức danh cao nêu ý kiến ngoài phạm vi quyền đã biết. | Ghi là ý kiến hoặc đề nghị; xác minh quyền trước khi dùng như quyết định có hiệu lực. |
| Nhiều người đồng ý bằng biểu quyết nhưng quy tắc đã có người sở hữu. | Kiểm tra cơ chế quyết định; số người đồng ý không tự thay thế thẩm quyền. |

Thẩm quyền không làm thông tin thiếu bằng chứng trở nên chính xác. Bằng chứng tốt cũng không tự cấp quyền cho người phân tích. BA cần giữ cả hai chiều để quyết định có căn cứ và đúng người.

## 4. Xác minh quyền theo từng đối tượng quyết định

Không chỉ hỏi “ai duyệt tài liệu?”. Hãy liệt kê những nội dung cần quyết định và xác minh riêng:

| Đối tượng | Điều cần kiểm tra |
|---|---|
| Quy tắc hiện hành | Ai xác nhận cách diễn đạt và nguồn quy tắc? |
| Thay chính sách | Ai được thay ngưỡng, điều kiện hoặc quyền phê duyệt? |
| Yêu cầu | Ai chấp nhận phạm vi và mức chi tiết để chuyển sang xây dựng? |
| Phương án kỹ thuật | Ai chịu trách nhiệm lựa chọn và chấp thuận thiết kế? |
| Ưu tiên | Ai được đổi thứ tự hoặc phạm vi trong giới hạn nguồn lực? |
| Nghiệm thu | Ai có quyền chấp nhận kết quả theo bằng chứng? |
| Chỉ số và mục tiêu | Ai xác nhận nghĩa đo, ngưỡng và cách kết luận? |
| Thay đổi liên hệ thống | Ai quyết định phần nghiệp vụ, phần hợp đồng thông tin và phần kỹ thuật ở mỗi bên? |

Nguồn có thể là phân công dự án, cơ chế quản trị hoặc xác nhận từ đầu mối đủ quyền. Cần lưu căn cứ phù hợp với tổ chức. Nếu chưa xác minh, ghi rõ “chưa xác định người đủ quyền” cùng việc cần làm tiếp, thay vì tự gán cho người dự họp gần nhất.

### 4.1. Tách quyền trên giao dịch với quyền thay đổi quy tắc

Tình huống phiếu chi có trưởng bộ phận và giám đốc duyệt các nhóm tiền khác nhau. Đó là quyền vận hành từng phiếu theo quy tắc. Nó chưa cho biết ai được sửa ngưỡng, ai phê duyệt đặc tả hoặc ai nghiệm thu hệ thống.

Người gửi phiếu có thể ký xác nhận nội dung phiếu của mình; điều đó chưa cho phép người đó thay chính sách. Tương tự, BA soạn bảng quyết định không có nghĩa BA được ban hành quy tắc trong bảng.

## 5. Tình huống phiếu chi: ai nói, ai xác nhận và ai quyết định?

### 5.1. Quy tắc bắt buộc

1. **Trước tiên kiểm tra số tiền là số nguyên dương**, theo đơn vị đồng.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Nếu hợp lệ và đủ chứng từ: **trưởng bộ phận** duyệt dưới 20.000.000 đồng; **giám đốc** duyệt từ 20.000.000 đồng.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Dữ kiện không cung cấp toàn bộ tiêu chí đủ chứng từ, cơ chế ủy quyền hoặc người được thay chính sách. Những phần đó cần được xác minh nếu ảnh hưởng phạm vi; chưa được tự thêm cho đủ mô hình.

### 5.2. Ba lớp tham gia minh họa

| Nội dung | Người cung cấp thông tin | Người xác nhận phù hợp | Quyết định cần đúng thẩm quyền |
|---|---|---|---|
| Cách lập và bổ sung phiếu | Người gửi và hỗ trợ. | Đại diện người thực hiện kiểm tra bản ghi thao tác. | Chấp nhận thay đổi quy trình hoặc yêu cầu trong phạm vi được giao. |
| Kiểm tra chứng từ | Người trực tiếp kiểm tra. | Người sở hữu tiêu chí nghiệp vụ xác nhận quy tắc. | Ban hành hoặc thay tiêu chí nếu có đề nghị. |
| Chọn cấp duyệt | Người gửi, hai cấp duyệt, kỹ thuật. | Chủ quy tắc và kiểm thử đối chiếu mô hình, ca biên. | Phê duyệt yêu cầu hoặc thay chính sách theo quyền riêng. |
| Dữ liệu đo chờ | Kỹ thuật, dữ liệu và vận hành. | Chủ chỉ số xác nhận nghĩa; kỹ thuật xác nhận nguồn. | Chấp thuận cách đo hoặc yêu cầu bổ sung trong phạm vi quyền. |
| Kết quả nghiệm thu | Kiểm thử và đại diện người dùng cung cấp bằng chứng. | Người được giao kiểm tra từng nhóm kết quả. | Người có quyền nghiệm thu chấp nhận, yêu cầu sửa hoặc hoãn. |

Các vai trò trong bảng có thể do cùng người đảm nhiệm; quyền thực tế phải được xác minh. Không lấy bảng minh họa làm giấy ủy quyền.

### 5.3. Một phát biểu phải được hiểu đúng nghĩa

Giả sử người kiểm tra nói: “Tôi đã đọc và nội dung ghi đúng cách tôi đang kiểm tra.” BA có thể ghi nhận bản mô tả thao tác đã được người đó xác nhận. Nếu chưa biết họ có quyền xác nhận chính sách, chưa được đổi trạng thái toàn bộ bộ quy tắc thành “đã phê duyệt”.

Giả sử kỹ thuật nói: “Có thể làm theo cách bỏ bước chứng từ trước định tuyến.” Đây là thông tin khả thi về một phương án, không phải quyết định cho phép bỏ quy tắc. Phiếu 25 triệu đồng thiếu chứng từ vẫn phải trả lại bổ sung, chưa chọn cấp, trừ khi có một thay đổi chính sách hợp lệ được xử lý trong bối cảnh thật. Bài thực hành này không cung cấp quyết định thay quy tắc.

## 6. Ghi nhận lời xác nhận và quyết định gắn với phiên bản

Một bản ghi cần đủ để người đọc biết chính xác điều đã được chấp nhận:

```text
Mã xác nhận hoặc quyết định:
Người, vai trò và căn cứ thẩm quyền:
Đối tượng, mã và phiên bản:
Phạm vi được xem xét:
Loại kết quả: cung cấp thông tin / xác nhận / phê duyệt
Kết quả và nội dung cụ thể:
Điều kiện, ngoại lệ và phần còn mở:
Ngày quyết định, thời điểm hiệu lực nếu có:
Bằng chứng liên quan:
Đầu mối cập nhật và bên cần nhận thông tin:
```

### 6.1. Vì sao phiên bản quan trọng?

Nếu người có quyền chấp thuận BR-01 phiên bản 1.2, rồi nhóm thay phần xử lý thiếu chứng từ ở phiên bản 1.3, không được tự áp chữ ký cũ cho nội dung mới. Cần đánh giá phần thay đổi, thẩm quyền và cơ chế rà soát lại phù hợp.

Không phải mọi sửa chính tả đều cần trình lại toàn bộ tài liệu. Nhưng phải phân biệt sửa hình thức với thay nghĩa, phạm vi hoặc hành vi. Khi nghi ngờ, đưa điểm khác biệt cụ thể cho người có trách nhiệm theo cơ chế đã thống nhất, tránh để người thực hiện tự đoán.

### 6.2. Giữ nguyên nội dung xác nhận khi tổng hợp

“Không thấy ý kiến khác về màn hình” không được tổng hợp thành “đã phê duyệt toàn bộ quy tắc”. “Đồng ý về hướng tiếp cận” không được biến thành “cho phép phát hành”. Nếu câu trả lời mơ hồ, BA cần làm rõ đối tượng, phần được chấp nhận và bước tiếp theo được phép.

Có thể tiếp tục những phần độc lập trong lúc chờ, nhưng nội dung chưa đủ quyền xác nhận phải giữ trạng thái phù hợp. Thời gian trôi qua không tự biến bản nháp thành bản có hiệu lực.

## 7. Xử lý xác nhận có điều kiện, vắng mặt và ủy quyền

### 7.1. Xác nhận có điều kiện

Ví dụ: “Chấp thuận bảng định tuyến theo số tiền; phần tiêu chí đủ chứng từ cần hoàn tất trước khi xây chức năng tự kiểm tra.” Phải ghi rõ:

- Phần đã được chấp nhận và mục đích sử dụng.
- Phần còn mở, ảnh hưởng và người xử lý.
- Điều kiện để tiếp tục hoặc trình xác nhận lại.
- Những yêu cầu và ca kiểm thử nào đang phụ thuộc.

Nếu công cụ chỉ có một trạng thái chung, cần thêm ghi chú hoặc tách nội dung để người xây dựng không hiểu nhầm mọi thứ đã sẵn sàng.

### 7.2. Người có quyền vắng mặt

BA xác minh người thay thế và phạm vi ủy quyền. Nếu chưa có căn cứ, ghi việc đang chờ và chuyển vấn đề theo cơ chế đã thống nhất. Người ở cùng cấp hoặc tham dự thay chưa mặc nhiên có toàn bộ quyền của người vắng mặt.

Có thể tiếp tục chuẩn bị nội dung, kiểm tra dữ liệu, lập ca biên hoặc phân tích phần không bị phụ thuộc. Không cần dừng mọi công việc; cần chặn đúng phần đang thiếu quyết định.

### 7.3. Ủy quyền phải có giới hạn đủ rõ

Cần biết đối tượng, thời gian, phạm vi và điều kiện. Người được thay mặt xác nhận bản ghi phỏng vấn chưa chắc được thay ngưỡng chính sách. Người được ký nghiệm thu một nhóm tính năng chưa chắc được chấp thuận mở rộng phạm vi toàn dự án.

Khi kết quả vượt phạm vi ủy quyền, phải quay lại đúng thẩm quyền hoặc chuyển cấp. Không dùng cách diễn đạt “đại diện nghiệp vụ” như một quyền chung cho mọi quyết định.

## 8. Khi nguồn thông tin mâu thuẫn

BA cần ghi từng phát biểu cùng nguồn và tình huống, không chọn nguồn thuận tiện nhất rồi xóa nguồn còn lại. Có thể xử lý theo trình tự:

1. Kiểm tra họ có nói về cùng thời điểm, loại phiếu, đơn vị và kênh không.
2. Đối chiếu quy tắc, phân công và phiên bản đang có hiệu lực.
3. Dùng một ví dụ mà hai cách hiểu cho kết quả khác nhau.
4. Phân tích ảnh hưởng đến yêu cầu, kiểm soát, dữ liệu và chỉ số.
5. Đưa đến người có quyền quyết định; ghi bất đồng hoặc điều kiện còn lại nếu cần.
6. Cập nhật những nội dung liên quan theo kết quả.

Ví dụ, hai người nói “trên 20 triệu” và “từ 20 triệu”. Ca đúng 20.000.000 đồng làm lộ khác biệt. Dữ kiện đã giao là giám đốc duyệt **từ** 20 triệu đồng sau khi đủ điều kiện; BA cần giữ đúng nghĩa đó trong mô hình và ca kiểm thử.

## 9. Làm rõ ai xác nhận chỉ số và kết quả sau thay đổi

Có thể đề xuất định nghĩa:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Nhóm kỹ thuật và dữ liệu xác nhận có nguồn phù hợp, nghĩa sự kiện và cách tính. Chủ quy trình hoặc chủ chỉ số xác nhận điều được đo có phù hợp mục đích, phạm vi và cách diễn giải hay không. Người có quyền xem xét kết quả quyết định hành động sau đánh giá.

Cần làm rõ giờ liên tục hay giờ làm việc, gửi lại, dữ liệu thiếu và phiếu còn chờ. Phiếu không hợp lệ hoặc thiếu chứng từ vẫn được chọn cấp là vi phạm điều kiện tiếp nhận, theo dõi riêng. Nếu mẫu số bằng 0, không tự báo tỷ lệ sai cấp 0%.

Người làm báo cáo ký tên chưa tự chứng minh mục tiêu đã đạt. Người nghiệm thu chức năng chấp thuận cũng chưa thay thế dữ liệu vận hành và phân tích giá trị sau triển khai.

## 10. Bài thực hành: diễn giải đúng lời đồng ý

### 10.1. Đề bài

Dùng quy tắc phiếu chi ở mục 5. Các phân công dưới đây chỉ là giả định riêng của bài tập:

- An là người lập phiếu, cung cấp thông tin về thao tác và xác nhận bản ghi trải nghiệm của mình.
- Bình kiểm tra chứng từ thực tế; chưa được giao quyền ban hành tiêu chí hoặc phê duyệt yêu cầu.
- Chi là chủ quy trình, được giao xác nhận quy tắc hiện hành và phê duyệt yêu cầu trong phạm vi chính sách hiện hành. Quyền thay chính sách hạn mức không nằm trong phân công này.
- Dũng là trưởng kỹ thuật, được quyết định phương án kỹ thuật; chưa có quyền thay nghiệp vụ.
- Hạnh thực hiện kiểm thử. Người có quyền nghiệm thu chưa được xác định.
- BA đang soạn BR-01 phiên bản 1.0; chưa có bản ghi ủy quyền khi Chi vắng mặt.

Nhóm nhận được năm phản hồi:

| Mã | Phản hồi |
|---|---|
| M1 | An: “Bản ghi phỏng vấn phản ánh đúng những gì tôi thực hiện.” |
| M2 | Bình: “Tôi xem bảng, đồng ý phần kiểm tra chứng từ theo cách đang làm.” |
| M3 | Dũng: “Kỹ thuật làm được cách chọn cấp trước rồi bổ sung chứng từ sau.” |
| M4 | Hạnh: “Bốn ca tôi chạy đều đạt, tôi đã ký bảng kết quả kiểm thử.” |
| M5 | Chi khi quay lại: “Chấp thuận quy tắc ngưỡng và thứ tự trong BR-01 v1.0. Phần tiêu chí đủ chứng từ cần xác nhận thêm; chưa đưa chức năng tự kiểm tra tiêu chí đó vào xây dựng.” |

Bốn ca đầu vào:

| Phiếu | Số tiền (đồng) | Chứng từ |
|---|---:|---|
| K01 | 0 | Đủ |
| K02 | 25.000.000 | Thiếu |
| K03 | 19.999.999 | Đủ |
| K04 | 20.000.000 | Đủ |

Yêu cầu:

1. Phân loại M1–M5 và ghi điều mỗi phản hồi cho phép kết luận.
2. Nêu ít nhất ba điều chưa được phép coi là đã phê duyệt.
3. Xác định kết quả đúng K01–K04; xử lý M3 theo cách phù hợp.
4. Viết bản ghi cho M5 với phần được chấp thuận, điều kiện và phần chưa được làm.
5. Nếu sau M5 BA sửa quy tắc thiếu chứng từ trong v1.1, nêu việc cần làm với xác nhận của v1.0.
6. Chọn hai câu hỏi cần giải quyết về quyền để tiếp tục nghiệm thu và xử lý đề nghị đổi chính sách.

### 10.2. Tự đối chiếu

| Phản hồi | Ý nghĩa đúng | Giới hạn |
|---|---|---|
| M1 | An xác nhận bản ghi thao tác của mình. | Chưa phê duyệt toàn bộ quy trình hoặc yêu cầu. |
| M2 | Bình cung cấp và xác nhận cách kiểm tra thực tế trong phạm vi kiến thức. | Chưa có quyền ban hành tiêu chí hoặc chấp thuận yêu cầu. |
| M3 | Thông tin khả thi về một phương án kỹ thuật. | Chưa cho phép đổi thứ tự nghiệp vụ, đang mâu thuẫn quy tắc đã giao. |
| M4 | Có bằng chứng bốn ca kiểm thử đã chạy và được người thực hiện ghi nhận. | Chưa phải quyết định nghiệm thu vì chưa xác định người đủ quyền; cũng chưa chứng minh toàn bộ vận hành đúng. |
| M5 | Quyết định có phạm vi và điều kiện từ người được giao quyền với yêu cầu hiện hành. | Chưa chấp thuận tiêu chí chứng từ còn mở hoặc chức năng tự kiểm tra phần đó; chưa sửa chính sách hạn mức. |

Chưa được coi toàn bộ BR-01 đã sẵn sàng xây dựng; chưa có nghiệm thu; chưa có quyền thay ngưỡng; chưa cho phép chọn cấp trước khi kiểm tra chứng từ. Phải giữ đúng các giới hạn này trong trạng thái bàn giao.

| Phiếu | Kết quả đúng |
|---|---|
| K01 | Số tiền không hợp lệ; chưa chọn cấp duyệt. |
| K02 | Trả lại bổ sung; chưa chọn cấp duyệt. |
| K03 | Chuyển trưởng bộ phận. |
| K04 | Chuyển giám đốc. |

Với M3, BA ghi mục đích nếu có, chỉ rõ mâu thuẫn, phân tích tác động và đưa đúng người xem xét nếu đó là đề nghị thay quy tắc. Dữ kiện bài chưa cho quyết định thay đổi nên kết quả K02 vẫn là trả lại trước khi chọn cấp.

Bản ghi M5 có thể viết:

```text
Đối tượng: BR-01 v1.0, phần thứ tự kiểm tra và quy tắc ngưỡng
Người quyết định: Chi, chủ quy trình, theo quyền phê duyệt yêu cầu trong chính sách hiện hành
Kết quả: Chấp thuận phần được chỉ rõ
Điều kiện: Tiêu chí đủ chứng từ chưa được chấp thuận đầy đủ
Giới hạn bước tiếp theo: Chưa xây chức năng tự kiểm tra tiêu chí còn mở
Việc tiếp: BA phối hợp Bình và chủ tiêu chí để làm rõ, trình đúng quyền
Cập nhật: Gắn điều kiện vào yêu cầu, mô hình và kế hoạch; thông báo kỹ thuật, kiểm thử
Bằng chứng: Lưu phản hồi cùng đúng phiên bản và thời điểm nhận
```

Nếu v1.1 thay nghĩa xử lý thiếu chứng từ, xác nhận v1.0 không tự phủ lên thay đổi. BA phải đánh giá tác động, chỉ rõ khác biệt, giữ trạng thái phù hợp và trình quyền quyết định theo cơ chế. Nếu thay đổi nhằm đảo thứ tự, nó còn trái quy tắc của tình huống và chưa được phép áp dụng.

Hai câu hỏi cần giải quyết là ai được quyền nghiệm thu nhóm chức năng, theo điều kiện và bằng chứng nào; ai được thay chính sách và cơ chế trình thay đổi ra sao. Không tự gán quyền đầu cho Hạnh vì đã ký kiểm thử hoặc quyền sau cho Chi ngoài phạm vi đã giao.

## 11. Áp dụng sự phân biệt vào các tình huống khác

**Hoàn tiền:** với đơn hàng 900.000 đồng, hai lần hoàn 300.000 và 200.000 đồng, yêu cầu thứ hai gửi trùng, cần người giải thích luồng, người xác nhận quy tắc nhận diện bản gửi lại và người có quyền chấp thuận giao dịch theo cơ chế. Nếu hai lần hợp lệ hoàn tất và bản trùng không tạo giao dịch mới, tổng hoàn 500.000 đồng, còn 400.000 đồng. Kỹ thuật báo nhận ba thông điệp chưa phải quyết định có ba lần hoàn hợp lệ.

**Fit–Gap:** so sánh hai CRM cần ý kiến người dùng, bằng chứng đáp ứng và người đủ quyền xem xét đánh đổi. Nhà cung cấp nói “có tính năng” là một nguồn thông tin, chưa thay việc kiểm chứng tình huống và xác nhận của bên có trách nhiệm.

**Lựa chọn nhà cung cấp:** ba hồ sơ độc lập với Fit–Gap phải được xét điều kiện trước chấm điểm. Bên chưa chứng minh đủ điều kiện bị loại ở bước đó. Người cung cấp hồ sơ, người kiểm tra bằng chứng, người xác nhận đủ điều kiện và người quyết định lựa chọn có thể khác nhau; cần ghi rõ vai trò từng bên.

**API giao hàng:** đối soát sự kiện sai thứ tự, trùng hoặc thất lạc theo mã vận đơn và mã sự kiện cần nguồn dữ liệu từ hai phía, người xác nhận nghĩa trạng thái và trách nhiệm quyết định khôi phục. Người gửi nhật ký chưa chắc có quyền thay quy tắc trạng thái. Chưa thấy sự kiện chưa đủ kết luận thất lạc nếu thiếu nguồn kỳ vọng và điều kiện chờ đã thống nhất.

## 12. Kiểm tra trước khi ghi “đã được duyệt”

BA cần trả lời được năm điều: nội dung nào, phiên bản nào, ai quyết định với quyền gì, có điều kiện gì và quyết định cho phép bước tiếp theo nào. Nếu một điều chưa rõ, cần làm rõ hoặc ghi giới hạn; không dùng một chữ ký hoặc lời đồng ý rộng hơn ý nghĩa thực tế của nó.

Trong hồ sơ năng lực BA, có thể lưu một bảng phân vai theo nội dung, bản ghi xác nhận có điều kiện và ví dụ xử lý đề nghị ngoài quyền. Những sản phẩm này cho thấy bạn giữ được đường nối từ thông tin đến bằng chứng và quyết định, giúp các bên tiếp tục công việc trên căn cứ chung.