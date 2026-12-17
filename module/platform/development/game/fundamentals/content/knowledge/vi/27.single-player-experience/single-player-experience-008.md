# Đánh giá trải nghiệm từ lần chơi đầu đến khi hoàn thành

> **Trọng tâm bài học:** Đánh giá hành trình chơi đơn từ lần tiếp xúc đầu, qua nghỉ và quay lại, đến hoàn thành hoặc một kết cục chưa hoàn thành được phân loại rõ. **Nguyên tắc cốt lõi:** Giữ mẫu số độc lập với sự kiện thành công, chỉ nhận mốc gameplay đã xác nhận và đối chiếu số liệu với quan sát có đồng thuận trước khi diễn giải trải nghiệm.

## Mục tiêu học tập

Sau bài học, người học cần thực hiện được những việc sau:

- Viết một kế hoạch đánh giá có câu hỏi, đối tượng, bản dựng, cửa sổ quan sát và điều kiện dừng rõ ràng.
- Phân biệt người tham gia, hành trình, phiên chơi, lần thử và sự kiện để không biến nhiều lần mở game thành nhiều người độc lập.
- Định nghĩa mốc gameplay đã xác nhận, không lấy ý định bấm nút hoặc màn hình kết quả làm bằng chứng thay thế.
- Tính thời gian sẵn sàng chơi qua nhiều phiên, trừ hợp của các khoảng tạm dừng mà không cộng trùng.
- Giữ riêng hoàn thành, kết thúc kỹ thuật, chủ động dừng, thiếu dữ liệu, dữ liệu mâu thuẫn và cửa sổ chưa đủ dài.
- Đọc đúng một funnel và trung vị thời gian có điều kiện, nêu được điều chúng chưa chứng minh.
- Biến một phát hiện cụ thể thành thay đổi có phạm vi và kế hoạch kiểm tra lại.

Một người có thể mở trò chơi, đi qua hướng dẫn, quay lại hôm sau rồi hoàn thành màn cuối. Một người khác mở cùng bản dựng nhưng không đi tiếp vì tay cầm chưa được nhận. Nếu chỉ nhìn tỷ lệ “đã xem màn hình kết quả”, hai câu chuyện này rất dễ bị diễn giải sai.

Bài này xây dựng một cách đánh giá **toàn bộ hành trình chơi đơn**: đặt câu hỏi trước khi đo, xác định chính xác mốc hoàn thành, theo dõi nhiều phiên mà không đếm người hai lần, và đối chiếu dấu vết kỹ thuật với điều người chơi thật sự trải nghiệm. Ví dụ xuyên suốt là trò chơi phi bạo lực **Nhà kính nhỏ**, nơi người chơi tưới cây, mở khu vườn mới và xác nhận hoàn thành chuyến tham quan.

Toàn bộ tên người, sự kiện và số liệu bên dưới là **dữ liệu tổng hợp do bài học tạo ra**. Mã chỉ kiểm tra mô hình phân tích trong bộ nhớ. Không có tuyển người tham gia, ghi hình, thử nghiệm thiết bị, thu thập tài khoản, chạy engine hay xác minh khả năng tiếp cận ngoài đời.

## 1. Bối cảnh và kiến thức chuẩn bị

Cần biết cấu trúc dữ liệu, sự kiện, timestamp, checkpoint, vòng đời màn hình và cách chạy JavaScript bằng Node.js. Không cần một dịch vụ analytics trả phí. Đối với trò chơi thật, cần thêm kỹ năng quan sát có đồng thuận, kiểm thử bản export và quản lý dữ liệu nghiên cứu.

“Đánh giá từ đầu đến cuối” không có nghĩa là bắt mọi người chơi hết. Nó có nghĩa là **phạm vi đánh giá bao gồm các điểm vào, nghỉ, quay lại, hoàn thành và dừng**, kể cả khi một hành trình không đi đến mốc cuối.

## 2. Chốt hợp đồng đánh giá trước khi xem biểu đồ

Một kế hoạch đủ dùng nên trả lời được bảy câu hỏi:

| Thành phần | Quyết định cần ghi trước | Ví dụ Nhà kính nhỏ |
|---|---|---|
| Câu hỏi | Muốn hiểu vấn đề nào? | Người mới có hiểu mục tiêu, tự thực hiện thao tác đầu, quay lại đúng chỗ và nhận biết kết thúc không? |
| Đơn vị | Đếm ai, đếm cái gì? | Một hành trình tiếp xúc đầu tiên cho mỗi người tham gia tổng hợp |
| Bản dựng | Nội dung, cấu hình, ngôn ngữ nào? | `garden-v1`, tuyến hoàn thành bắt buộc đã biết, tiếng Việt |
| Điểm vào | Đã bao gồm cài đặt, tải tài nguyên chưa? | Registry bắt đầu trước khi có sự kiện sẵn sàng điều khiển |
| Mốc cuối | Điều gì xác nhận đã xong? | Hệ thống gameplay đã commit trạng thái cuối và phát `finish_commit` |
| Thời gian | Theo dõi bao lâu và chốt dữ liệu khi nào? | Ví dụ số học dùng 500 giây theo đồng hồ lịch cho mỗi hành trình |
| Quyền dừng | Người tham gia và nhóm nghiên cứu dừng ra sao? | Có thể nghỉ hoặc kết thúc; rút quyền sử dụng dữ liệu được xử lý riêng |

**500 giây là hằng số của bài tập, không phải thời lượng khuyên dùng cho trò chơi thật.** Với một trò chơi dài, cửa sổ có thể trải qua nhiều ngày. Cần chọn theo câu hỏi, thể loại, điều kiện tham gia và khả năng quay lại thực tế, rồi giữ định nghĩa đó khi so sánh.

### 2.1. Tách chất lượng hành trình khỏi ý đồ giữ chân bằng mọi giá

Bốn mục tiêu sau không tương đương:

1. Người chơi tìm được việc cần làm.
2. Người chơi thực hiện được việc đó bằng phương thức điều khiển phù hợp.
3. Người chơi muốn tiếp tục hoặc chủ động nghỉ rồi quay lại.
4. Người chơi đi đến mốc kết thúc đã định nghĩa.

Có thể cải thiện mục 1 và 2 mà không tăng mục 4 trong một cửa sổ ngắn. Ngược lại, bỏ mọi lựa chọn và ép đi một đường có thể làm tỷ lệ hoàn thành tăng nhưng trải nghiệm kém hơn.

Đừng chọn “tăng số phút” làm mục tiêu thay cho câu hỏi thiết kế. Một người hiểu nhanh và kết thúc sớm không nhất thiết là vấn đề. Một người đi chậm để đọc truyện, ngắm vườn hay chỉnh điều khiển cũng không nhất thiết đang gặp khó khăn.

### 2.2. Đặt giới hạn phát biểu cùng với mục tiêu

Một hợp đồng đánh giá nên ghi cả điều không đo được:

- Sự kiện hiển thị không chứng minh văn bản đã được đọc hoặc hiểu.
- Timestamp gửi yêu cầu âm thanh không chứng minh người chơi nghe được.
- Đạt mốc trong mô hình không chứng minh bản export không kẹt vật lý.
- Hoàn thành không tự chứng minh hài lòng, công bằng, dễ tiếp cận hay muốn chơi lại.
- Không quay lại trong cửa sổ chưa chứng minh lý do là chán.
- Một nhóm nhỏ thuận tiện không đại diện cho mọi người chơi.

Các giới hạn này không làm dữ liệu vô ích. Chúng giúp chọn đúng bằng chứng tiếp theo.

## 3. Đồng thuận, quyền nghỉ và ranh giới dữ liệu

Nếu thực hiện nghiên cứu thật, hãy giải thích bằng ngôn ngữ dễ hiểu: đang kiểm tra điều gì, ai quan sát, có ghi âm hoặc ghi hình không, dữ liệu dùng ở đâu và ai được xem. Hướng dẫn về đồng thuận của GOV.UK nhấn mạnh tính tự nguyện, phạm vi sử dụng và khả năng dừng hoặc rút đồng thuận. Đây là hướng dẫn phương pháp; quy trình pháp lý cụ thể của dự án cần được kiểm tra riêng. [GOV.UK: Getting informed consent](https://www.gov.uk/service-manual/user-research/getting-users-consent-for-research).

Trong kế hoạch của bài, có ba quyết định khác nhau:

| Quyết định | Ý nghĩa | Không được tự suy ra |
|---|---|---|
| Tạm nghỉ | Dừng tương tác một lúc, có thể tiếp tục | Không phải thất bại hoặc bỏ game |
| Dừng tham gia lượt này | Kết thúc quan sát; dữ liệu trước đó chỉ dùng nếu phạm vi đã đồng ý vẫn cho phép | Không tự đổi thành “không đủ kỹ năng” |
| Rút quyền sử dụng dữ liệu | Áp dụng quy trình loại bỏ/ngừng dùng dữ liệu theo phạm vi đã thỏa thuận | Không giữ lại chỉ vì người đó đã hoàn thành |

Mã minh họa chọn **chính sách đơn giản và nghiêm ngặt cho bản báo cáo**: khi `withdrawn: true`, bỏ toàn bộ hành trình đó khỏi đầu ra phân tích, dù trước đó có hoàn thành. Đây không phải triển khai quyền xóa dữ liệu. Nó không xóa bản sao, log, backup, đoạn ghi âm hay bảng tra danh tính trong một hệ thống thực.

### 3.1. Chỉ thu thông tin phục vụ câu hỏi

Không cần ghi toàn bộ hồ sơ, nội dung chat, trạng thái thế giới hoặc tên thật để biết một hành trình có qua mốc hay không. Dùng mã nghiên cứu, phiên bản nội dung, thiết bị ở mức cần thiết và trạng thái bằng chứng. Mã nghiên cứu vẫn có thể liên kết trở lại một người; không gọi nó là “ẩn danh” chỉ vì không chứa tên.

Hướng dẫn quản lý dữ liệu nghiên cứu của GOV.UK đề cập tối thiểu hóa thông tin, giới hạn chia sẻ và dùng trong phạm vi đồng thuận. Với bài này, đó là cơ sở cho việc tách danh sách liên hệ khỏi dữ liệu phân tích, không phải một chứng nhận tuân thủ cho mã ví dụ. [GOV.UK: Managing user research data](https://www.gov.uk/service-manual/user-research/managing-user-research-data-participant-privacy).

### 3.2. Không biến đánh giá thành bài thi của người chơi

Người quan sát nên nói rõ đang kiểm tra trò chơi, không chấm điểm con người. Không giữ người tham gia ở tình huống khó chịu để đủ số liệu. Cho phép đổi thiết bị hoặc dùng hỗ trợ đã thỏa thuận; ghi thay đổi để phân tích đúng thay vì gọi nó là “gian lận”.

Nếu cần nhiệm vụ có người điều phối, đặt mục tiêu có ý nghĩa nhưng không chỉ sẵn đường đi. Quan sát và câu hỏi trung lập giúp tìm vấn đề mà sự kiện không giải thích được. Đây là cách vận dụng nguyên tắc của nghiên cứu usability có điều phối, không phải cam kết rằng một kịch bản duy nhất phù hợp mọi thể loại. [GOV.UK: Using moderated usability testing](https://www.gov.uk/service-manual/user-research/using-moderated-usability-testing).

## 4. Lập bản đồ hành trình thay vì chỉ kiểm tra đoạn mở đầu

Một tuyến đánh giá chơi đơn nên có ít nhất các đoạn sau. Không phải đoạn nào cũng cần là bước bắt buộc trong funnel.

| Đoạn | Câu hỏi quan sát | Bằng chứng kỹ thuật hỗ trợ | Bằng chứng cần thêm |
|---|---|---|---|
| Mở lần đầu | Có tìm được lối bắt đầu và cài đặt cần thiết? | Tải, lỗi, phiên sẵn sàng, route màn hình | Quan sát điều hướng trên bản thật |
| Hiểu mục tiêu đầu | Có nói được việc muốn làm tiếp theo? | Đã hiện mục tiêu, yêu cầu trợ giúp | Câu trả lời tự do, không mớm |
| Thao tác có ý nghĩa đầu | Có thực hiện được hành động thay đổi thế giới? | Commit tưới cây đầu tiên | Khó khăn điều khiển và phản hồi |
| Nhịp giữa | Có dùng lại cơ chế ở tình huống mới? | Mốc tiến trình, số lần thử | Chiến lược, khám phá tự chọn, nhịp nghỉ |
| Nghỉ và quay lại | Có hiểu mình đang ở đâu và làm gì tiếp? | Load đúng save, khôi phục mục tiêu, phiên mới | Kiểm tra trí nhớ ngữ cảnh, không chỉ đọc log |
| Gần kết thúc | Có biết còn thiếu điều kiện gì? | Điều kiện cuối chưa/đã đủ | Độ rõ của mục tiêu, cảm giác dồn ép hoặc kéo dài |
| Kết thúc | Gameplay đã xác nhận và người chơi nhận ra điều đó? | `finish_commit`; hiển thị kết quả riêng | Hiểu kết quả, nhận xét sau chơi, lựa chọn chơi lại/nghỉ |

### 4.1. Mốc tùy chọn không nên làm hỏng tuyến hợp lệ

Nhà kính nhỏ cho phép bỏ qua phần giải thích bằng chữ. Một người có thể đã quen điều khiển hoặc muốn học bằng thử nghiệm. Vì thế `tutorial_view` không phải điều kiện bắt buộc trước `first_action` trong ví dụ.

Nếu buộc mọi người đi qua màn hướng dẫn để biểu đồ đẹp, bạn đang thay đổi trải nghiệm cần đánh giá. Hãy có funnel phụ cho người tự chọn mở hướng dẫn và ghi rõ mẫu số của funnel đó.

Tương tự, nhánh trang trí tùy chọn, đoạn truyện có thể đọc sau hoặc màn thử thách phụ không được tự động biến thành “chưa hoàn thành hành trình chính”. Tuyến và phiên bản nội dung phải định nghĩa trước.

### 4.2. Kiểm tra cả khả năng nghỉ lẫn tiếp tục

Một đợt chơi mượt không bù được lỗi load làm mất chìa khóa sau khi quay lại. Với mỗi checkpoint quan trọng, đánh giá hai lớp:

- **Tính đúng:** nhân vật, vật phẩm, thế giới và mục tiêu được khôi phục nhất quán.
- **Tính dễ hiểu:** người chơi biết cái gì đã được giữ, cái gì cần làm tiếp và vì sao.

Bài này không triển khai save/load. Nó chỉ ghi nhận phiên quay lại và mốc cuối. Muốn kết luận lớp thứ nhất đúng, cần kiểm thử trạng thái trong engine; muốn kết luận lớp thứ hai rõ, cần quan sát bằng phương thức phù hợp với người chơi.

## 5. Chọn đúng đơn vị và giữ mẫu số độc lập với sự kiện

### 5.1. Bốn đơn vị thường bị trộn

- **Người tham gia:** đơn vị có thể xuất hiện ở nhiều buổi, nhiều thiết bị.
- **Hành trình:** một lượt trải nghiệm dài hạn theo câu hỏi và phiên bản đã định.
- **Phiên:** một khoảng sẵn sàng chơi; có thể tạm dừng bên trong.
- **Lần thử:** một lần giải tình huống, có thể retry nhiều lần trong cùng phiên.

Trong ví dụ, mỗi người có đúng một hành trình tiếp xúc đầu tiên trong cohort. Nhiều phiên của cùng hành trình được gộp theo định danh, không tăng số người. Retry không tạo người mới và cũng không tự tạo hành trình độc lập.

Nếu muốn đánh giá lần chơi lại, hãy định nghĩa cohort hoặc lượt riêng; mô hình thống kê phải thừa nhận việc các lượt của cùng một người có liên quan. Không được nhân số quan sát độc lập chỉ bằng cách chia một người thành nhiều dòng.

### 5.2. Registry phải tồn tại trước khi có telemetry

Nếu chỉ lấy danh sách `launch_ready` làm mẫu số, người bị lỗi trước khi phát sự kiện sẽ biến mất. Bài dùng registry đã ghi nhận hành trình trước. Người không có sự kiện vẫn xuất hiện với trạng thái chưa rõ.

Registry không phải danh sách mọi lượt cài game trong cửa hàng. Nó là tập được phép phân tích trong kế hoạch này. Những ai ngoài phạm vi không được suy ra từ sự kiện lạc vào.

### 5.3. Nhóm tiếp xúc đầu và nhóm quay lại trả lời hai câu khác nhau

Đừng trộn người đã biết đường vào câu hỏi “người mới có tìm được mục tiêu đầu không”. Nếu so sánh hai bản dựng, ghi trước yếu tố quen thuộc, thiết bị, ngôn ngữ và cấu hình hỗ trợ có thể ảnh hưởng kết quả.

Khi phù hợp với câu hỏi thực nghiệm, có thể tổ chức phân nhóm và ngẫu nhiên hóa trong các nhóm đã định để kiểm soát nguồn biến thiên đã biết. NIST mô tả randomized blocks theo logic giữ yếu tố nhóm ổn định và so sánh yếu tố quan tâm bên trong nhóm. Bài không thực hiện phân bổ người thật hoặc ước lượng tác động nhân quả. [NIST: Randomized block designs](https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm).

### 5.4. Chỉ so sánh tỷ lệ theo cửa sổ khi đã có đủ cửa sổ

Với thời điểm bắt đầu \(a_i\), cửa sổ \(W\), mốc dữ liệu \(T\):

\[
\text{đủ cửa sổ}_i \iff a_i + W \le T
\]

Người mới vào gần mốc chốt không được có cùng nhãn “chưa xong sau W” như người đã theo dõi đủ W. Để tránh chọn người hoàn thành nhanh có lợi hơn, báo cáo so sánh cửa sổ cố định của mã **chỉ dùng toàn bộ nhóm đã đủ cửa sổ**, kể cả một người chưa đủ cửa sổ đã hoàn thành sớm. Nhóm chưa đủ cửa sổ được báo riêng, không bị xóa khỏi registry.

Đây là lựa chọn phân tích mô tả cho bài, không phải phương pháp duy nhất. Không cập nhật mẫu số tùy theo kết quả đẹp hay xấu.

## 6. Thiết kế bằng chứng sự kiện đáng tin

Funnel là cách nhìn số hành trình qua các bước có thứ tự. Tài liệu Unity Analytics mô tả cả số người qua bước và thời gian giữa các bước; nó không thay thế việc chọn đúng định nghĩa sự kiện của trò chơi. [Unity Analytics: Funnels](https://docs.unity.com/en-us/analytics/funnels/funnels).

Ví dụ dùng chuỗi mốc bắt buộc:

```text
đã ghi danh
  → launch_ready
  → first_action
  → checkpoint
  → finish_commit
```

### 6.1. Ai được phát mốc nào?

| Sự kiện | Nguồn có quyền xác nhận | Không dùng thay thế |
|---|---|---|
| `launch_ready` | Adapter đã hoàn tất chuẩn bị điều khiển và nội dung theo hợp đồng | Chỉ mở tiến trình ứng dụng |
| `first_action` | Gameplay commit hành động có ý nghĩa đầu tiên | Input down hoặc animation start |
| `checkpoint` | Trạng thái tiến trình đã đạt checkpoint bắt buộc của tuyến | Đi ngang icon checkpoint |
| `finish_commit` | Gameplay xác nhận điều kiện cuối và cập nhật trạng thái | Xem credits, bấm “Hoàn tất”, hiện popup |
| `tutorial_view` | Hệ thống trình bày | Không chứng minh học được |
| `result_view` | Hệ thống trình bày | Không chứng minh gameplay đã hoàn thành |
| `technical_end` | Chẩn đoán kỹ thuật theo quy ước | Không tự suy từ mất kết nối log |
| `participant_stop` | Lựa chọn dừng đã xác nhận theo quy trình | Không suy từ im lặng |

`result_view` có thể xuất hiện sớm do lỗi UI. Trong mã, nó không tăng bất cứ bước tiến trình nào. Sau `finish_commit`, nó chỉ là trình bày kết quả đã có.

### 6.2. Định danh và tính bất biến

Mỗi event có `id`, `run`, `seq`, `kind`, `at`, `arrived` và `session`.

- `id` giống nhau và payload nghiệp vụ giống nhau: truyền lại, chỉ tính một lần.
- `id` giống nhau nhưng nội dung khác: dữ liệu mâu thuẫn, không chọn bản có lợi.
- `seq` thiếu hoặc trùng: không đoán mốc trung gian đã xảy ra.
- Timestamp gameplay giảm khi seq tăng: lỗi hợp đồng thời gian.
- Event nằm trong khoảng pause hoặc phiên không khớp: không đủ tin cậy cho tuyến này.
- Các bản dựng hoặc tuyến có ý nghĩa khác phải có phạm vi định danh và định nghĩa riêng.

Cửa sổ đã chốt có hai thời điểm: **sự kiện xảy ra đến đâu** và **dữ liệu nhận đến đâu**. Mã dùng `occurredThrough` và `analysisAt`. Một mốc xảy ra sớm nhưng đến muộn có thể chưa có trong bản báo cáo ban đầu. Báo cáo cập nhật phải có phiên bản/mốc chốt mới, không âm thầm sửa số cũ rồi coi như chưa từng khác.

### 6.3. Không biến dữ liệu lỗi thành tiến trình hợp lệ

Trong thiết kế bảo thủ của ví dụ, nếu chuỗi mốc của một hành trình mâu thuẫn, toàn bộ prefix tiến trình của hành trình đó bị giữ lại khỏi funnel và outcome là `data_issue`. Registry vẫn giữ hành trình đó trong mẫu số đủ cửa sổ.

Đây là một chính sách có đánh đổi: giữ mất mát bằng chứng ở chỗ dễ nhìn thay vì phát hành một prefix có thể sai. Dự án khác có thể chọn prefix đã xác minh theo nguồn độc lập, nhưng phải định nghĩa rõ, kiểm thử và báo phần bị loại. Không được âm thầm bỏ hành trình lỗi khỏi mẫu số.

```mermaid
flowchart TD
  A["Kế hoạch, cohort và quyền sử dụng"] --> B["Registry trước sự kiện"]
  B --> C["Chuẩn hóa phiên và khoảng pause"]
  C --> D["Chốt thời gian xảy ra và nhận dữ liệu"]
  D --> E{"Định danh, seq và mốc có nhất quán?"}
  E -- "Không" --> F["Giữ mẫu số; đánh dấu dữ liệu có vấn đề"]
  E -- "Có" --> G{"Đã đủ cửa sổ?"}
  G -- "Chưa" --> H["Báo nhóm cửa sổ còn mở riêng"]
  G -- "Rồi" --> I["Funnel và outcome tách loại"]
  I --> J["Thời gian lịch và exposure riêng"]
  F --> K["Đối chiếu kỹ thuật và quan sát"]
  H --> K
  J --> K
  K --> L["Một phát hiện; một thay đổi có phạm vi"]
  L --> M["Kiểm tra lại và ghi giới hạn"]
```

## 7. Thời gian lịch, thời gian chơi và thời gian có cơ hội hoàn thành

### 7.1. Ba đại lượng khác nhau

1. **Thời gian lịch:** từ lúc bắt đầu hành trình đến mốc. Bao gồm khoảng giữa hai phiên.
2. **Thời gian sẵn sàng chơi đã ghi nhận:** tổng các đoạn phiên đã sẵn sàng, trừ các khoảng pause có bằng chứng.
3. **Thời gian tiếp xúc với một cơ hội cụ thể:** chỉ phần mà mốc trước đã đạt và hoạt động liên quan có thể diễn ra theo hợp đồng.

Không gọi thời gian mở ứng dụng là “thời gian chủ động chơi” nếu có tải dài, mất focus hoặc menu không cho tương tác. Ngược lại, đừng tự trừ thời gian đứng yên; người chơi có thể đọc, suy nghĩ hoặc lập kế hoạch.

Mã gọi đại lượng thứ hai là `observedReadySeconds`. Đây là thời gian sẵn sàng **theo log**, không phải đo mức chú ý của con người.

### 7.2. Tính bằng hợp khoảng, không cộng ngây thơ

Với các phiên hợp lệ \(S\), các khoảng tạm dừng \(P\), điểm cắt \(e\):

\[
E(a,e)=\left|\left(\bigcup S\right)\cap[a,e)\right|
       -\left|\left(\bigcup P\right)\cap[a,e)\right|
\]

Điều kiện của công thức trong mã: các phiên của cùng hành trình không chồng nhau; mọi pause nằm trong phiên tương ứng. Các pause có thể chồng nhau và được gộp trước khi trừ.

Ví dụ A:

- Phiên 1: `[0,120)`; pause `[20,40)`.
- Phiên 2: `[300,420)`; pause `[330,350)`.
- Hoàn thành tại `400`, nên cắt phiên 2 ở `400`.

Tính được:

\[
(120-20)+(100-20)=180\text{ giây sẵn sàng}
\]

Thời gian lịch đến hoàn thành là `400` giây. Khoảng `[400,420)` sau khi hoàn thành không thuộc thời gian đến mốc, dù người chơi còn xem kết quả. Hai đại lượng 180 và 400 không mâu thuẫn.

### 7.3. “Có nguy cơ xảy ra mốc” không có nghĩa “chắc chắn sẽ hoàn thành”

Trong phân tích thời gian đến một mốc, có thể dùng khái niệm **time at risk**: thời gian một hành trình đang được quan sát và còn có thể đi đến mốc đó. Với checkpoint → kết thúc, người chưa đến checkpoint không đóng góp exposure của đoạn này.

Bài chỉ tổng hợp **exposure sẵn sàng đã ghi nhận sau checkpoint**. Nó không xây mô hình hazard, không ước lượng xác suất hoàn thành tương lai và không coi mọi trường hợp mất dấu là kiểm duyệt độc lập.

Nếu một game cho phép đạt mốc trong menu, trong cutscene hoặc khi chạy offline không ghi nhận, cần đổi hợp đồng exposure. Nếu người chơi có nhiều thiết bị hoạt động đồng thời, mô hình một chuỗi phiên không chồng nhau của bài không còn phù hợp.

### 7.4. Chưa đủ cửa sổ, thiếu log và chủ động dừng không cùng một loại

NIST trình bày dữ liệu right-censored như tình huống chỉ quan sát được đến một giới hạn thời gian mà chưa biết thời điểm sự kiện về sau. Bài mượn sự phân biệt “chưa quan sát thấy” với “không bao giờ xảy ra”, không áp thẳng mô hình độ tin cậy máy móc sang con người. [NIST: Censoring](https://www.itl.nist.gov/div898/handbook/apr/section1/apr131.htm).

Trong hành trình chơi:

- **Cửa sổ chưa đủ:** biết còn thời gian theo kế hoạch; báo riêng.
- **Mất telemetry:** không biết hoạt động thật sau mốc cuối; không gán thời gian còn lại thành chơi hoặc không chơi.
- **Dừng vì sự cố kỹ thuật:** là một outcome cạnh tranh có ý nghĩa thiết kế.
- **Tự chọn dừng:** cần tôn trọng lựa chọn; nếu có lý do tự nguyện cung cấp thì phân tích đúng phạm vi.
- **Rút đồng thuận:** xử lý quyền dùng dữ liệu, không chỉ thêm một hàng “bỏ cuộc”.

Không tính thời gian đến hoàn thành bằng cách lấy trung vị của người xong rồi điền cho người còn lại. Không chạy Kaplan–Meier hay phép so sánh thời gian chỉ vì thư viện có sẵn mà chưa kiểm tra giả định và cơ chế mất dấu.

## 8. Sản phẩm mẫu: cùng một funnel, nhiều câu chuyện khác nhau

### 8.1. Đầu vào và các quy ước

Tất cả thời gian là **giây tổng hợp trên cùng một trục thời gian nghiên cứu**, không phải ngày giờ máy thật. Hành trình đủ cửa sổ khi thời điểm được ghi danh cộng 500 không vượt 900. Báo cáo chỉ nhận event xảy ra đến 900 và đã đến bộ phân tích đến 1000.

Registry có 12 hành trình tổng hợp:

- A–I: cùng bản dựng, tiếp xúc đầu, đồng ý, chưa rút quyền dùng dữ liệu.
- R: đã từng tiếp xúc, để ở cohort quay lại riêng.
- X: đã rút quyền sử dụng dữ liệu theo chính sách của bài.
- N: chưa đồng ý.

Các dòng R, X, N không đóng góp funnel, thời gian hay chi tiết outcome. Số loại trừ trong ví dụ chỉ dùng để kiểm thử nội bộ; khi báo cáo thật, phải cân nhắc cả nguy cơ lộ thông tin từ ô nhỏ.

| Dòng | Tình huống | Exposure được dùng ở mốc chốt | Outcome |
|---|---|---:|---|
| A | Hai phiên; hoàn thành lúc 400, còn xem kết quả sau đó | 180 | Hoàn thành |
| B | Sự cố tại 220; có 30 giây pause trong phiên | 90 | Kỹ thuật |
| C | Đến checkpoint rồi tự chọn dừng tại 160 | 150 | Chủ động dừng |
| D | Log chỉ đến 120; không có terminal xác nhận | 100 | Thiếu dữ liệu |
| E | Ghi danh tại 700; hạn là 1200, vượt 900 | 120 | Cửa sổ còn mở |
| F | Hoàn thành tại 260; cùng event được gửi lại | 210 | Hoàn thành một lần |
| G | Mốc hoàn thành lúc 180 nhưng đến tại 1100 | 200 ở bản chốt đầu | Thiếu dữ liệu ở bản đầu |
| H | Có launch và hành động đầu nhưng nhảy thẳng đến finish, thiếu checkpoint bắt buộc | 200 từ phiên; mốc bị giữ lại | Dữ liệu có vấn đề |
| I | Có registry nhưng không có telemetry | 0 giây đã ghi nhận, không biết trải nghiệm thật | Thiếu dữ liệu |

Số 0 của I không có nghĩa người đó chơi 0 giây. Nó chỉ nghĩa không có giây sẵn sàng nào được ghi nhận trong đầu vào được phép dùng. Tương tự, 200 giây của H chỉ dựa vào hợp đồng phiên riêng; không hợp thức hóa chuỗi mốc sai.

### 8.2. Đầu ra cần có

Sản phẩm hoàn chỉnh là chương trình tự chứa ở mục 9 cùng báo cáo JSON ở mục 10: nhận registry, phiên và sự kiện; phân loại từng hành trình; rồi xuất funnel, outcome, exposure và các trung vị có điều kiện. Nghiệm thu bằng các giá trị dưới đây và kiểm thử hồi quy, không bằng một ảnh biểu đồ thiếu mẫu số.

- `eligible = 9`: A–I.
- `mature = 8`: A, B, C, D, F, G, H, I.
- `notMature = 1`: E.
- Funnel đóng theo thứ tự: `8 → 6 → 6 → 4 → 2`.
- Outcome của tám hành trình đủ cửa sổ: `2 finished, 1 technical, 1 voluntary_stop, 3 missing, 1 data_issue`.
- Tổng exposure sẵn sàng đã ghi nhận của nhóm đủ cửa sổ: `1.130 giây`.
- Trung vị exposure đến hoàn thành **chỉ trong hai người đã xong**: `195 giây`.
- Trung vị thời gian lịch đến hoàn thành **chỉ trong hai người đã xong**: `305 giây`.

Tại checkpoint, có bốn hành trình đủ tin cậy đi vào đoạn cuối: A, C, F, G. Exposure sau checkpoint lần lượt là `60, 30, 60, 100`, tổng `250 giây`. Hai hoàn thành, một dừng, một thiếu dữ liệu.

Thiết kế chọn các đầu ra này vì:

1. Registry giữ được trường hợp không có log, nên mẫu số không phụ thuộc khởi động thành công.
2. Cửa sổ trưởng thành được chọn độc lập với kết quả, tránh thưởng cho cohort mới chỉ gồm người kết thúc nhanh.
3. Seq và danh tính event ngăn bản gửi lại hoặc UI lỗi tạo thêm hoàn thành.
4. Đồng hồ lịch và exposure tách riêng, giữ khác biệt giữa nghỉ qua phiên và chờ trong trò chơi.
5. Các outcome cạnh tranh vẫn nhìn thấy; không dồn hết vào nhãn “người chơi bỏ”.
6. Bản báo cáo đóng băng có mốc nhận dữ liệu, nên event đến muộn tạo bản phân tích mới có thể đối chiếu.

Giới hạn: đây là một tuyến bốn mốc cố định, không phải định dạng analytics phổ quát. Những tuyến hợp lệ khác hoặc hệ thống log có khoảng trống cho phép cần mô hình riêng, không sửa seq một cách tùy tiện.

## 9. Ví dụ JavaScript tự chứa

Chép toàn bộ khối mã sau vào một tệp JavaScript do bạn tự tạo và chạy bằng `node`. Chỉ dùng thư viện chuẩn `node:assert/strict`. Không gửi dữ liệu ra mạng, không mở tài khoản hoặc đọc tệp save nào.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
function ok(value, message) { checks++; assert.ok(value, message); }
function eq(actual, expected) { checks++; assert.deepEqual(actual, expected); }
function rejects(fn) { checks++; assert.throws(fn); }
const copy = x => JSON.parse(JSON.stringify(x));
const KINDS = new Set([
  "launch_ready", "first_action", "checkpoint",
  "finish_commit", "technical_end", "participant_stop",
  "tutorial_view", "result_view"
]);
const STAGES = ["launch_ready", "first_action", "checkpoint", "finish_commit"];
const PLAN = Object.freeze({
  build: "garden-v1", followup: 500,
  occurredThrough: 900, analysisAt: 1000
});
function nat(x) { return Number.isSafeInteger(x) && x >= 0; }
function requireThat(x, text) { if (!x) throw new Error(text); }
function union(intervals) {
  const a = intervals.filter(([s,e]) => e > s)
    .map(x => [...x]).sort((x,y) => x[0]-y[0] || x[1]-y[1]);
  const out = [];
  for (const [s,e] of a) {
    const last = out[out.length-1];
    if (last && s <= last[1]) last[1] = Math.max(last[1], e);
    else out.push([s,e]);
  }
  return out;
}
const length = a => a.reduce((n,[s,e]) => n + e-s, 0);
function intersect(a, lo, hi) {
  return a.map(([s,e]) => [Math.max(s,lo),Math.min(e,hi)])
    .filter(([s,e]) => e > s);
}
function validateSessions(run) {
  requireThat(Array.isArray(run.sessions) && run.sessions.length <= 16, "sessions");
  const names = new Set();
  const ordered = [...run.sessions].sort((a,b) => a.start-b.start);
  let previousEnd = run.assignedAt;
  for (const s of ordered) {
    requireThat(typeof s.id === "string" && s.id.length > 0 &&
      !names.has(s.id), "session identity");
    names.add(s.id);
    requireThat(nat(s.start) && nat(s.end) && s.end > s.start &&
      s.start >= run.assignedAt && s.start >= previousEnd, "session bounds/overlap");
    previousEnd = s.end;
    requireThat(Array.isArray(s.pauses) && s.pauses.length <= 32, "pause cap");
    for (const p of s.pauses) {
      requireThat(Array.isArray(p) && p.length===2 &&
        nat(p[0]) && nat(p[1]) && p[0] < p[1] &&
        p[0] >= s.start && p[1] <= s.end, "pause bounds");
    }
  }
}
function exposure(run, lo, hi) {
  if (hi <= lo) return 0;
  const ready = union(intersect(run.sessions.map(s => [s.start,s.end]),lo,hi));
  const paused = union(intersect(run.sessions.flatMap(s => s.pauses),lo,hi));
  // Sessions cannot overlap; each pause is contained in its session.
  return length(ready) - length(paused);
}
function eventSignature(e) {
  // Delivery time is not part of the immutable business event.
  return JSON.stringify([e.run,e.seq,e.kind,e.at,e.session]);
}
function inReadySession(run,e) {
  const s = run.sessions.find(s => s.id === e.session);
  // A marker at the recorded closing instant is allowed. Durations use [start,end).
  return s && e.at >= s.start && e.at <= s.end &&
    !s.pauses.some(([a,b]) => e.at >= a && e.at < b);
}
function analyzeRun(run, raw, plan) {
  validateSessions(run);
  const deadline = run.assignedAt + plan.followup;
  const cutoff = Math.min(deadline,plan.occurredThrough);
  const mature = deadline <= plan.occurredThrough;
  const events = raw.filter(e => e.run===run.id &&
    e.arrived <= plan.analysisAt && e.at <= cutoff);
  const unique = new Map();
  let prefix = [], terminal = null, issue = null;
  try {
    requireThat(events.length <= 128, "event cap");
    for (const e of events) {
      requireThat(typeof e.id==="string" && e.id.length>0 &&
        nat(e.seq) && e.seq>0 && KINDS.has(e.kind) &&
        nat(e.at) && nat(e.arrived) && e.arrived>=e.at &&
        e.at>=run.assignedAt && typeof e.session==="string", "event shape");
      const old = unique.get(e.id);
      if (old) requireThat(eventSignature(old)===eventSignature(e), "event id conflict");
      else unique.set(e.id,e);
    }
    const ordered = [...unique.values()].sort((a,b) => a.seq-b.seq);
    let previousAt = run.assignedAt;
    for (let i=0;i<ordered.length;i++) {
      const e = ordered[i];
      requireThat(e.seq===i+1, "sequence gap/conflict");
      requireThat(e.at>=previousAt && inReadySession(run,e), "time/session");
      previousAt=e.at;
      if (terminal) {
        requireThat(terminal.kind==="finish_commit" && e.kind==="result_view",
          "event after terminal");
        continue;
      }
      if (STAGES.includes(e.kind)) {
        requireThat(e.kind===STAGES[prefix.length], "milestone order");
        prefix.push(e);
        if (e.kind==="finish_commit") terminal=e;
      } else if (e.kind==="technical_end" || e.kind==="participant_stop") {
        terminal=e;
      } else {
        requireThat(prefix.length>=1, "presentation before launch");
      }
    }
  } catch (error) {
    issue=error.message;
    // Do not publish a possibly inconsistent milestone prefix.
    prefix=[]; terminal=null;
  }
  const outcome = issue ? "data_issue" :
    terminal?.kind==="finish_commit" ? "finished" :
    terminal?.kind==="technical_end" ? "technical" :
    terminal?.kind==="participant_stop" ? "voluntary_stop" :
    mature ? "missing" : "open_window";
  const end = terminal ? terminal.at : cutoff;
  const checkpoint = prefix.find(e => e.kind==="checkpoint");
  return {
    id:run.id, player:run.player, mature, outcome, issue,
    stages:prefix.map(e => e.kind),
    observedReadySeconds:exposure(run,run.assignedAt,end),
    checkpointExposure: checkpoint ? exposure(run,checkpoint.at,end) : null,
    finishActiveSeconds:outcome==="finished" ?
      exposure(run,run.assignedAt,terminal.at) : null,
    finishCalendarSeconds:outcome==="finished" ? terminal.at-run.assignedAt : null
  };
}
function median(values) {
  if (!values.length) return null;
  const a=[...values].sort((x,y)=>x-y), i=Math.floor(a.length/2);
  return a.length%2 ? a[i] : (a[i-1]+a[i])/2;
}
function evaluate(registry,raw,plan=PLAN) {
  requireThat(nat(plan.followup) && plan.followup>0 &&
    nat(plan.occurredThrough) && nat(plan.analysisAt) &&
    plan.analysisAt>=plan.occurredThrough, "plan");
  requireThat(Array.isArray(registry) && registry.length<=1000 &&
    Array.isArray(raw) && raw.length<=20000, "input cap");
  const ids=new Set(),players=new Set(), cohort=[];
  const excluded={noConsent:0,withdrawn:0,otherBuild:0,returning:0,notYetAssigned:0};
  for (const r of registry) {
    requireThat(typeof r.id==="string" && !ids.has(r.id), "run identity");
    ids.add(r.id);
    requireThat(typeof r.player==="string" && typeof r.build==="string" &&
      typeof r.consent==="boolean" && typeof r.withdrawn==="boolean" &&
      typeof r.firstExposure==="boolean" && nat(r.assignedAt), "registry shape");
    // Consent applies to this frozen report, including retrospective deletion.
    if (!r.consent) { excluded.noConsent++; continue; }
    if (r.withdrawn) { excluded.withdrawn++; continue; }
    if (r.build!==plan.build) { excluded.otherBuild++; continue; }
    if (!r.firstExposure) { excluded.returning++; continue; }
    if (r.assignedAt>plan.occurredThrough) { excluded.notYetAssigned++; continue; }
    requireThat(!players.has(r.player), "more than one first journey per participant");
    players.add(r.player);
    cohort.push(r);
  }
  for (const e of raw) {
    requireThat(e && typeof e.run==="string" && nat(e.at) && nat(e.arrived),
      "unroutable event");
  }
  const rows=cohort.map(r => analyzeRun(r,raw,plan));
  const mature=rows.filter(r=>r.mature);
  const counts={finished:0,technical:0,voluntary_stop:0,missing:0,data_issue:0,open_window:0};
  for (const r of mature) counts[r.outcome]++;
  const funnel=[mature.length,...STAGES.map((_,i)=>
    mature.filter(r=>r.stages.length>i).length)];
  const finish=mature.filter(r=>r.outcome==="finished");
  const checkpointRows=mature.filter(r=>r.checkpointExposure!==null);
  return {
    plan:{...plan},excluded,eligible:rows.length,
    mature:mature.length,notMature:rows.length-mature.length,
    matureOutcomes:counts,funnel,
    matureObservedReadySeconds:mature.reduce((n,r)=>n+r.observedReadySeconds,0),
    finishedOnlyActiveMedian:median(finish.map(r=>r.finishActiveSeconds)),
    finishedOnlyCalendarMedian:median(finish.map(r=>r.finishCalendarSeconds)),
    checkpointTransition:{
      entered:checkpointRows.length,
      knownReadySeconds:checkpointRows.reduce((n,r)=>n+r.checkpointExposure,0),
      outcomes:checkpointRows.map(r=>r.outcome).sort()
    },rows
  };
}
function participant(id,assignedAt=0,sessions=[]) {
  return {id,player:"synthetic-"+id,build:"garden-v1",consent:true,
    withdrawn:false,firstExposure:true,assignedAt,sessions};
}
function session(id,start,end,pauses=[]) { return {id,start,end,pauses}; }
function event(run,seq,kind,at,sessionId,arrived=at+1) {
  return {id:run+"-"+seq,run,seq,kind,at,session:sessionId,arrived};
}
const registry=[
  participant("A",0,[session("a1",0,120,[[20,40]]),session("a2",300,420,[[330,350]])]),
  participant("B",100,[session("b1",100,220,[[150,180]])]),
  participant("C",0,[session("c1",10,160)]),
  participant("D",0,[session("d1",20,120)]),
  participant("E",700,[session("e1",700,850,[[720,750]])]),
  participant("F",50,[session("f1",50,260)]),
  participant("G",0,[session("g1",0,200)]),
  participant("H",0,[session("h1",0,200)]),
  participant("I"),
  {...participant("R"),firstExposure:false},
  {...participant("X"),withdrawn:true},
  {...participant("N"),consent:false}
];
const raw=[
  event("A",1,"launch_ready",0,"a1"),
  event("A",2,"first_action",50,"a1"),
  event("A",3,"checkpoint",320,"a2"),
  event("A",4,"finish_commit",400,"a2"),
  event("A",5,"result_view",410,"a2"),
  event("B",1,"launch_ready",100,"b1"),
  event("B",2,"first_action",140,"b1"),
  event("B",3,"technical_end",220,"b1"),
  event("C",1,"launch_ready",10,"c1"),
  event("C",2,"first_action",70,"c1"),
  event("C",3,"checkpoint",130,"c1"),
  event("C",4,"participant_stop",160,"c1"),
  event("D",1,"launch_ready",20,"d1"),
  event("D",2,"first_action",60,"d1"),
  event("E",1,"launch_ready",700,"e1"),
  event("E",2,"first_action",800,"e1"),
  event("F",1,"launch_ready",50,"f1"),
  event("F",2,"first_action",100,"f1"),
  event("F",3,"checkpoint",200,"f1"),
  event("F",4,"finish_commit",260,"f1"),
  event("F",4,"finish_commit",260,"f1",270),
  event("G",1,"launch_ready",0,"g1"),
  event("G",2,"first_action",40,"g1"),
  event("G",3,"checkpoint",100,"g1"),
  event("G",4,"finish_commit",180,"g1",1100),
  event("H",1,"launch_ready",0,"h1"),
  event("H",2,"first_action",30,"h1"),
  event("H",3,"finish_commit",100,"h1")
];
const original=JSON.stringify({registry,raw});
const report=evaluate(registry,raw);
eq(report.eligible,9); eq(report.mature,8); eq(report.notMature,1);
eq(report.excluded,{noConsent:1,withdrawn:1,otherBuild:0,returning:1,notYetAssigned:0});
eq(report.funnel,[8,6,6,4,2]);
eq(report.matureOutcomes,{
  finished:2,technical:1,voluntary_stop:1,missing:3,data_issue:1,open_window:0
});
eq(report.finishedOnlyActiveMedian,195);
eq(report.finishedOnlyCalendarMedian,305);
eq(report.matureObservedReadySeconds,1130);
eq(report.checkpointTransition,{
  entered:4,knownReadySeconds:250,
  outcomes:["finished","finished","missing","voluntary_stop"]
});
eq(report.rows.find(r=>r.id==="A").observedReadySeconds,180);
eq(report.rows.find(r=>r.id==="E").observedReadySeconds,120);
eq(report.rows.find(r=>r.id==="I").outcome,"missing");
eq(JSON.stringify({registry,raw}),original);

// Delivery order and an identical retransmission cannot improve completion.
eq(evaluate(registry,[...raw].reverse()),report);
eq(evaluate(registry,[...raw,copy(raw[0])]),report);
const late=evaluate(registry,raw,{...PLAN,analysisAt:1200});
eq(late.funnel,[8,6,6,4,3]);
eq(late.matureOutcomes.finished,3);
eq(late.rows.find(r=>r.id==="G").finishActiveSeconds,180);
eq(report.matureOutcomes.finished,2); // Old frozen report remains unchanged.
const withoutF=raw.filter(e=>!(e.run==="F" && e.kind==="finish_commit"));
const prematureView=event("F",4,"result_view",260,"f1");
eq(evaluate(registry,[...withoutF,prematureView]).matureOutcomes.finished,1);
const conflict={...raw.find(e=>e.run==="F" && e.seq===4),at:250};
eq(evaluate(registry,[...raw,conflict]).rows.find(r=>r.id==="F").outcome,"data_issue");
const gap=raw.filter(e=>!(e.run==="A" && e.seq===2));
eq(evaluate(registry,gap).rows.find(r=>r.id==="A").outcome,"data_issue");
const malformed=copy(registry); malformed[0].sessions[1].start=110;
rejects(()=>evaluate(malformed,raw));
const duplicatePlayer=copy(registry); duplicatePlayer[1].player=duplicatePlayer[0].player;
rejects(()=>evaluate(duplicatePlayer,raw));
const withdrawal=copy(registry); withdrawal[0].withdrawn=true;
const removed=evaluate(withdrawal,raw);
eq(removed.eligible,8);eq(removed.mature,7);
eq(removed.rows.some(r=>r.id==="A"),false);
eq(removed.matureOutcomes.finished,1);
// Withdrawal policy here excludes all of that participant's eligible journey.
const futureEvent=[...raw,event("D",3,"checkpoint",950,"d1",951)];
eq(evaluate(registry,futureEvent),report);
const gapInPause=copy(raw);
gapInPause.find(e=>e.run==="D" && e.seq===2).at=60;
const pauseRegistry=copy(registry);pauseRegistry.find(r=>r.id==="D").sessions[0].pauses=[[50,70]];
eq(evaluate(pauseRegistry,gapInPause).rows.find(r=>r.id==="D").outcome,"data_issue");

// Interval-union checks against an independent integer-cell oracle.
for(let seed=0;seed<64;seed++){
  const pauses=Array.from({length:5},(_,j)=>{
    const a=(seed*7+j*11)%90;return [a,Math.min(100,a+5+(j%3)*5)];
  });
  const r=participant("T",0,[session("t",0,100,pauses)]);
  validateSessions(r);
  let oracle=0;
  for(let t=0;t<100;t++) if(!pauses.some(([a,b])=>t>=a&&t<b)) oracle++;
  eq(exposure(r,0,100),oracle);
  eq(exposure(r,0,40)+exposure(r,40,100),oracle);
  eq(exposure(r,0,100),exposure({...r,sessions:[{...r.sessions[0],pauses:[...pauses].reverse()}]},0,100));
}
// Every mature enrolled journey is accounted for, including no telemetry.
eq(Object.values(report.matureOutcomes).reduce((a,b)=>a+b,0),report.mature);
ok(report.funnel.every((x,i,a)=>i===0 || x<=a[i-1]),"monotone funnel");
console.log(JSON.stringify({
  eligible:report.eligible,mature:report.mature,notMature:report.notMature,
  funnel:report.funnel,outcomes:report.matureOutcomes,
  knownReadySeconds:report.matureObservedReadySeconds,
  finishedOnlyActiveMedian:report.finishedOnlyActiveMedian,
  finishedOnlyCalendarMedian:report.finishedOnlyCalendarMedian,
  checkpointTransition:report.checkpointTransition,
  checks
},null,2));
```

## 10. Chạy ví dụ và đọc đúng kết quả

Khi chạy khối mã nguyên bản, phần cuối in báo cáo có các giá trị sau. Đây là bản trình bày rút gọn của JSON để dễ đối chiếu:

```json
{
  "eligible": 9,
  "mature": 8,
  "notMature": 1,
  "funnel": [8, 6, 6, 4, 2],
  "outcomes": {
    "finished": 2,
    "technical": 1,
    "voluntary_stop": 1,
    "missing": 3,
    "data_issue": 1,
    "open_window": 0
  },
  "knownReadySeconds": 1130,
  "finishedOnlyActiveMedian": 195,
  "finishedOnlyCalendarMedian": 305,
  "checkpointTransition": {
    "entered": 4,
    "knownReadySeconds": 250,
    "outcomes": [
      "finished", "finished", "missing", "voluntary_stop"
    ]
  },
  "checks": 225
}
```

### 10.1. Funnel không có nghĩa là bốn tỷ lệ độc lập

Trong `8 → 6 → 6 → 4 → 2`:

- `6/8 = 75%` có mốc launch đáng tin.
- `6/6 = 100%` trong số đã launch có hành động đầu.
- `4/6 ≈ 66,7%` trong số có hành động đầu đến checkpoint.
- `2/4 = 50%` trong số có checkpoint có hoàn thành đã nhận được.
- `2/8 = 25%` là tỷ lệ hoàn thành quan sát được của cohort đủ cửa sổ theo định nghĩa bảo thủ này.

Các con số không giải thích lý do. Ví dụ H không đóng góp launch đáng tin vì toàn chuỗi bị giữ lại do thứ tự mốc sai. Điều đó khác với khẳng định H không bao giờ thấy game. Một bảng chất lượng dữ liệu phải đi cùng funnel.

### 10.2. Vì sao 195 không phải “thời gian hoàn thành điển hình của mọi người”?

Chỉ A và F có hoàn thành đáng tin:

- A: active `180`, lịch `400`.
- F: active `210`, lịch `210`.

Vì vậy:

\[
\operatorname{median}_{\text{đã hoàn thành}}(180,210)=195
\]

\[
\operatorname{median}_{\text{đã hoàn thành}}(400,210)=305
\]

Không có thời gian hoàn thành của B, C, D, G, H, I trong bản chốt đầu. Không được coi outcome thiếu thời gian là 0, là 500, hay là 195. Nếu một bản dựng làm người gặp khó dừng sớm, trung vị trong số ít người xong có thể giảm trong khi trải nghiệm chung tệ hơn.

### 10.3. Tổng 1.130 giây chỉ là tổng phần đã có bằng chứng

Con số gồm exposure của tám hành trình đủ cửa sổ và cắt ở terminal đã xác nhận khi có. Nó còn chứa 200 giây phiên của H, dù mốc gameplay của H bị nghi vấn. Điều này được nêu rõ để không trộn chất lượng hai nguồn.

Nó **không** là:

- Tổng thời gian thật mọi người đã chơi.
- Mẫu số xác suất hoàn thành.
- Tổng thời gian đủ điều kiện của từng cơ chế.
- Bằng chứng mức tập trung.
- Chỉ số tối ưu hóa phải tăng.

Nếu hợp đồng phiên cũng không đáng tin, không phát hành tổng này. Mã chặn các phiên chồng nhau, pause sai biên và dữ liệu phiên sai hình dạng bằng lỗi, thay vì âm thầm dựng một báo cáo có vẻ chính xác.

### 10.4. Dữ liệu đến muộn phải để lại dấu vết phiên bản

Ở `analysisAt = 1000`, finish của G chưa nhận được nên G là `missing`. Với cùng `occurredThrough = 900` nhưng nhận đến `1200`, G có finish đáng tin:

- Funnel thành `[8,6,6,4,3]`.
- Số hoàn thành tăng từ 2 lên 3.
- Exposure đến finish của G là 180, không phải toàn bộ phiên 200.
- Bản report cũ không đổi trong bộ nhớ.

Không gọi việc tăng này là cải thiện trò chơi; **bản dựng không đổi, chỉ bằng chứng đã đến thêm**. Nếu sửa thời gian chốt mà không ghi lại, một nhóm có thể tưởng một thay đổi thiết kế đã tạo ra tác động vốn chỉ do pipeline.

## 11. Từ mô hình trong bộ nhớ sang bản dựng chơi được

### 11.1. Adapter phải xác minh hợp đồng, không chỉ đổi tên trường

Mã ví dụ dùng các khoảng đã biết và timestamp cùng trục tổng hợp. Khi tích hợp thực tế:

1. Chỉ phát mốc sau khi trạng thái nguồn đã commit.
2. Xác định `journeyId`, `sessionId`, epoch sau load và phiên bản tuyến.
3. Chuyển timestamp từ đồng hồ runtime sang trục phân tích bằng quy ước đã kiểm thử.
4. Ghi thời điểm nhận riêng; không thay thời điểm xảy ra bằng giờ máy chủ nhận.
5. Định nghĩa trạng thái “ready” và tất cả lý do đóng/mở khoảng đo.
6. Ghi buffer chưa gửi, lỗi ghi nhận và giới hạn bộ nhớ theo chính sách.
7. Khi thiếu hoặc mất dữ liệu, phát hiện được trạng thái chưa biết thay vì tự nối mốc.
8. Kiểm thử bản export, pause, focus, offline, crash và quay lại bằng thiết bị mục tiêu.
9. Kiểm tra khả năng thu hồi quyền dùng dữ liệu ở mọi kho liên quan.
10. Kiểm tra rằng cơ chế đo không thay đổi nhịp chơi hoặc tạo hitch đáng kể.

Mô hình chỉ từ chối overlap cùng hành trình; nó không đồng bộ nhiều thiết bị. Đồng hồ hệ điều hành có thể thay đổi, các phiên có time origin khác nhau và sự kiện offline có thể đến muộn. Không gộp trực tiếp số tick từ hai lần chạy khác nhau.

### 11.2. Kiểm tra kỹ thuật và nghiên cứu trải nghiệm là hai đường bằng chứng

Nếu người chơi bị đứng hình, cần log lỗi, profile và tái hiện kỹ thuật trước khi kết luận màn quá khó. Tài liệu Godot mô tả debugger, lỗi và profiler cho các loại công việc khác nhau. Những công cụ đó hỗ trợ tìm nguyên nhân kỹ thuật; chúng không đo sự hiểu mục tiêu hoặc cảm xúc của người chơi. [Godot: Debugger panel](https://docs.godotengine.org/en/stable/tutorials/scripting/debug/debugger_panel.html).

Không chạy debugger gắn breakpoint trong một lần đo nhịp độ rồi coi thời gian ấy là gameplay bình thường. Ghi rõ môi trường debug/export, phần đo CPU/GPU và trạng thái instrument. Mã Node ở đây không cung cấp số liệu engine, CPU, GPU, độ trễ input hay khung hình.

### 11.3. Những việc cần kiểm tra trực tiếp trên game thật

Một vòng kiểm tra đầu–cuối nên đi qua:

- Vào từ profile mới và ngôn ngữ đã chọn.
- Đổi phím hoặc phương thức điều khiển trước hành động đầu.
- Bỏ qua giải thích tùy chọn mà vẫn có tuyến tiến trình hợp lệ.
- Làm sai một lần và thử lại, kiểm tra cả phần giữ lại và phần reset.
- Nghỉ ở giữa; đóng mở lại; xác minh mục tiêu và trạng thái save.
- Thực hiện một nhánh phụ rồi quay về tuyến chính.
- Đến mốc cuối; đối chiếu gameplay commit, UI kết quả, âm thanh và trạng thái lưu.
- Quay lại sau khi đã hoàn thành, không nhận thưởng hoặc cộng điểm lại vì chỉ mở UI.
- Dừng tham gia bằng lối đã giải thích, không phải tìm một nút ẩn.

Một lượt dùng chuột không đại diện cho tay cầm, bàn phím, cảm ứng hay công nghệ hỗ trợ. W3C WAI lưu ý cần phối hợp đánh giá với người dùng và đánh giá tiêu chuẩn, đồng thời tránh khái quát từ một vài người. Nguồn này áp dụng trực tiếp cho Web; khi vận dụng sang game native, cần đối chiếu công cụ và hướng dẫn nền tảng thực tế. [W3C WAI: Involving Users in Evaluating Web Accessibility](https://www.w3.org/WAI/test-evaluate/involving-users/).

Bản phân tích hiện tại chưa thực hiện bất kỳ bước nào trong danh sách này trên engine.

## 12. Kết hợp số liệu, quan sát và câu hỏi sau chơi

### 12.1. Ghi điều thấy được trước, diễn giải sau

Một mẫu ghi chú hữu ích:

| Trường | Ví dụ tổng hợp | Cần tránh |
|---|---|---|
| Ngữ cảnh | Sau load checkpoint, dùng tay cầm, chữ lớn | “Người chơi yếu” |
| Dấu vết | Mở menu 3 lần trong 45 giây, không có action commit | Gọi ngay là “không hiểu” |
| Câu nói được phép ghi | “Mình không biết cây này đã được tưới chưa” | Tự gán suy nghĩ không được nói |
| Giả thuyết | Phản hồi trạng thái cây chưa đủ rõ sau load | Xem giả thuyết như nguyên nhân đã chứng minh |
| Bằng chứng cần thêm | Kiểm tra state/view sau load; hỏi trung lập việc họ đang chờ | Chỉ nhìn tỷ lệ hoàn thành |
| Thay đổi thử | Giữ trạng thái tưới bằng icon và nhãn, không chỉ animation ngắn | Đồng thời sửa input, luật và phần thưởng |
| Kiểm tra lại | Lặp nhiệm vụ quay lại với nhóm/thiết bị phù hợp | Bắt chính người đã biết câu trả lời giả làm người mới |

Một câu hỏi sau chơi có thể là: “Lúc mở lại khu vườn, bạn nghĩ việc tiếp theo là gì?” Nó hữu ích hơn câu gợi ý: “Bạn có thấy mục tiêu mới quá mờ không?”

Think-aloud, nhiệm vụ được giao và người quan sát đều có thể thay đổi cách chơi. Nếu cần đánh giá nhịp tự nhiên, hãy có phần chơi ít can thiệp phù hợp và ghi khác biệt giao thức. Không trộn thời gian vừa chơi vừa giải thích thành tốc độ chơi tự nhiên mà không chú thích.

### 12.2. Chọn thay đổi bằng mức độ ảnh hưởng và độ chắc của bằng chứng

Với ví dụ Nhà kính nhỏ:

| Phát hiện | Điều đã biết | Hướng xử lý ưu tiên |
|---|---|---|
| B kết thúc kỹ thuật | Có terminal từ nguồn kỹ thuật | Tái hiện lỗi và kiểm tra pipeline trước khi chỉnh độ khó |
| H có finish không qua checkpoint | Trái hợp đồng tuyến hiện tại | Điều tra phiên bản/route/instrumentation; chưa tăng completion |
| Nhiều người không hiểu mục tiêu sau load | Chỉ kết luận khi đã có quan sát phù hợp | Cải thiện tóm tắt mục tiêu và trạng thái; retest quay lại |
| Người hoàn thành nhanh hơn | Chỉ biết thời gian của người xong | Kiểm tra outcome còn lại và thành phần cohort |
| Người chọn nghỉ | Có lựa chọn dừng, chưa chắc biết lý do | Tôn trọng; dùng lý do tự nguyện nếu có phạm vi đồng ý |
| Còn rất nhiều `missing` | Chất lượng bằng chứng chưa đủ | Sửa đo lường hoặc cách theo dõi trước khi tuyên bố cải thiện |

Đừng cố dùng một điểm tổng hợp duy nhất để “bù” sự cố mất save bằng mức hài lòng cao của người khác. Báo lỗi nghiêm trọng, rào cản truy cập và mất dữ liệu theo từng hạng mục. Trọng số chỉ có ý nghĩa khi nhóm đã hiểu chúng làm mất đi điều gì.

### 12.3. Một biên bản kết luận ngắn nhưng kiểm tra lại được

Một bản báo cáo nội bộ nên có:

- Câu hỏi và điều kiện áp dụng.
- Phiên bản build, tuyến nội dung và mốc dữ liệu.
- Registry/cohort, số đủ cửa sổ và các loại loại trừ.
- Funnel có tử số/mẫu số; bảng outcome riêng.
- Thời gian lịch, exposure và thời gian trong số người hoàn thành với nhãn đúng.
- Chất lượng dữ liệu: đến muộn, conflict, seq gap, missing.
- Quan sát hoặc nhận xét đã được phép dùng, không lộ danh tính không cần thiết.
- Giả thuyết thiết kế, bằng chứng ủng hộ/chưa đủ và một thay đổi có phạm vi.
- Kế hoạch kiểm tra lại, bao gồm nguy cơ tạo vấn đề ở bước khác.
- Những điều chưa thể kết luận.

Không đưa raw report có `player` và `id` lên công khai chỉ vì ví dụ in được object. Dữ liệu thật cần một lớp xuất bản phù hợp khán giả, quyền xem, giới hạn ô nhỏ và phạm vi đồng ý.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân thường gặp | Cách sửa cụ thể |
|---|---|---|
| Launch đạt 100% dù người tham gia báo không vào được game | Registry lấy từ event launch | Dùng nguồn ghi danh độc lập; giữ dòng không có telemetry |
| Tỷ lệ hoàn thành tăng sau khi mở báo cáo lại | Bổ sung event đến muộn nhưng đổi mốc không được ghi | Lưu cutoff xảy ra/nhận, phiên bản truy vấn và chênh lệch |
| Hiện kết quả là coi như xong | UI đóng vai trò nguồn tiến trình | Chỉ nhận commit từ gameplay; UI đọc trạng thái đó |
| Nhiều phiên thành nhiều người mới | Group theo session thay vì journey/participant | Chốt đơn vị; nối bằng định danh trong phạm vi được phép |
| Người mới đến gần ngày chốt bị gọi là bỏ cuộc | Cửa sổ quan sát khác nhau | Tách chưa đủ cửa sổ; so sánh cohort đã đủ thời gian |
| Người chủ động nghỉ bị gán không có kỹ năng | Outcome và suy diễn bị trộn | Tách stop/technical/missing; dùng lý do tự nguyện, không chẩn đoán |
| Trung vị rất đẹp nhưng ít người xong | Chỉ phân tích người hoàn thành | Luôn đi kèm denominator, outcome và mất dấu |
| Thời gian pause bị trừ hai lần | Cộng từng pause chồng nhau | Hợp khoảng trước; kiểm tra containment và origin |
| Người không có log bị tính là chơi 0 giây thật | “0 đã đo” bị đánh đồng “0 đã xảy ra” | Đặt nhãn known/observed; không điền lịch sử tưởng tượng |
| Mất dữ liệu được coi là kiểm duyệt ngẫu nhiên | Chưa hiểu vì sao ngừng gửi | Điều tra cơ chế; không chạy suy luận thời gian tự động |
| Lượt retest nhanh hơn bị coi là bản mới tốt hơn | Người đã biết nội dung | Tách first exposure, returning và so sánh phù hợp |
| Báo đã ẩn danh vì chỉ có mã ID | Còn bảng liên hệ hoặc dấu vết nhận diện | Kiểm tra toàn bộ đường liên kết và khán giả báo cáo |
| Chỉ sửa analytics, chưa mở bản export | Mô hình toán thay cho trải nghiệm thật | Kiểm thử input/save/UI và quan sát trên game thật |
| Qua checklist được gọi là chứng nhận tiếp cận | Kiểm thử tự động bị thổi thành bằng chứng toàn diện | Nêu rõ phạm vi, cần người dùng/công nghệ hỗ trợ và tiêu chuẩn phù hợp |

## Bài thực hành

Các bài độc lập, không cộng dồn thay đổi. Dữ kiện đều tổng hợp. Hãy ghi đáp án trước khi mở phần tự đối chiếu. Nếu dùng mã mục 9, tạo bản sao dữ liệu trong bộ nhớ bằng `copy`; không sửa registry gốc dùng cho các kiểm thử khác.

### Bài 1 — Mẫu số theo cửa sổ cố định

Kế hoạch mới có `followup = 600`, `occurredThrough = 1000`, `analysisAt = 1100`. Có ba hành trình tiếp xúc đầu, cùng build, đồng ý và chưa rút quyền:

- J ghi danh tại 0; đủ bốn mốc đúng thứ tự tại 0, 100, 200, 300.
- K ghi danh tại 500; launch tại 500; chưa có terminal.
- L ghi danh tại 100; không có telemetry.

Hỏi:

1. Có bao nhiêu hành trình eligible, mature, notMature?
2. Tỷ lệ hoàn thành quan sát được trong cohort mature là bao nhiêu? L thuộc loại nào?
3. Nếu K hoàn thành hợp lệ tại 700, có đưa K vào mẫu số mature của bản chốt này không? Vì sao?

Đầu ra: một bảng cohort ngắn, kèm một câu nêu giới hạn tỷ lệ.

### Bài 2 — Exposure qua hai phiên

Một hành trình ghi danh tại 0:

- Phiên U1: `[0,100)`, pause `[20,50)` và `[40,60)`.
- Phiên U2: `[200,320)`, pause `[240,250)`.
- Đến checkpoint tại 220, hoàn thành tại 300.

Tính:

1. Tổng thời gian sẵn sàng đến finish.
2. Thời gian lịch đến finish.
3. Exposure sau checkpoint.
4. Ghi lặp lại pause `[20,50)` có đổi kết quả không?
5. Nếu U2 bị ghi bắt đầu tại 90 thay vì 200, có nên cộng hai phiên rồi tiếp tục xuất bản không?

Đầu ra: phép tính có hợp khoảng và quyết định khi dữ liệu chồng phiên.

### Bài 3 — Truyền lại, đến muộn và màn hình kết quả

Hành trình V có phiên `[0,300)` không pause, ghi danh tại 0, cửa sổ 500, mọi event có seq liên tiếp. Bản chốt dùng `occurredThrough = 900` và `analysisAt = 1000`.

Chuỗi gameplay:

- launch seq 1 tại 0, nhận tại 1.
- first_action seq 2 tại 50, nhận tại 51.
- checkpoint seq 3 tại 100, nhận tại 101.
- finish_commit seq 4 tại 200, nhận tại 1100.

Trả lời riêng từng tình huống:

1. Outcome ở bản chốt đầu và ở bản nhận đến 1200?
2. Nếu gửi lại event finish đúng cùng ID/payload ở thời điểm nhận 1150, có thêm một completion không?
3. Trong một bản sao độc lập, thêm cùng ID finish nhưng `at = 210`, nhận 1101. Ở mốc nhận 1200 phải làm gì?
4. Trong một bản sao khác, thay finish bằng `result_view` seq 4 tại 190, nhận 191. Có xong gameplay không?

Đầu ra: bốn quyết định, giải thích nguồn có quyền xác nhận.

### Bài 4 — Quan sát không tự giải thích nguyên nhân

Dữ liệu tổng hợp sau load checkpoint:

- UI đã phát “mục tiêu đã hiển thị”.
- Trong 45 giây sẵn sàng, người chơi mở menu ba lần, chưa có action commit.
- Người đó nói: “Mình không biết cây này đã được tưới chưa.”
- Không ghi nhận lỗi runtime; chưa kiểm tra state của cây trong bản export.

Hãy:

1. Ghi hai sự kiện quan sát được hoặc lời tự báo, không gán nhãn tâm lý.
2. Đề xuất ít nhất hai giả thuyết có thể phân biệt.
3. Chọn một thay đổi đầu tiên có phạm vi.
4. Nêu kiểm tra kỹ thuật và kiểm tra trải nghiệm cần làm trước khi gọi thay đổi là thành công.

Đầu ra: biên bản 6–10 dòng; không dùng “người chơi không chú ý” làm kết luận.

### Bài 5 — Đừng biến exposure thành xác suất

Bốn hành trình đã tới checkpoint. Theo thời gian sẵn sàng kể từ checkpoint:

- A hoàn thành ở giây 60.
- F hoàn thành ở giây 60.
- C tự chọn dừng tại giây 30; phạm vi đồng ý cho phép dùng phần trước khi dừng.
- G có log sẵn sàng đến giây 100, chưa có terminal; sau đó mất dấu.

Hỏi:

1. Tổng exposure đã ghi nhận là bao nhiêu?
2. Trung vị thời gian trong số đã hoàn thành?
3. Có được nói mọi người thường hoàn thành sau 60 giây không?
4. Có được dùng `2 / tổng exposure` làm xác suất hoàn thành?
5. G có tự động là trường hợp kiểm duyệt độc lập để chạy mô hình suy luận không?

Đầu ra: hai phép tính và ba giới hạn diễn giải.

### Bài 6 — Hồi quy cho người đến muộn và rút quyền dùng dữ liệu

Dùng fixture gốc mục 9, tạo hai bản sao độc lập:

**Nhánh A:** thêm cho E:

- checkpoint seq 3 tại 820, session `e1`, nhận 821.
- finish_commit seq 4 tại 840, session `e1`, nhận 841.

Giữ nguyên `PLAN`. Kiểm tra eligible, mature, notMature, outcome của E và exposure đến finish. Trung vị active của cohort mature có đổi không?

**Nhánh B:** không thêm event cho E; chỉ đặt `withdrawn = true` cho F trong bản sao registry.

Kiểm tra eligible, mature, số finish, funnel và việc F còn xuất hiện trong `rows` hay không. Nêu một việc mà mã chưa thực hiện để xử lý rút đồng thuận trong hệ thống thật.

Đầu ra: ít nhất tám assertion có ý nghĩa và một câu về giới hạn quyền riêng tư.

<details>
<summary>Đáp án và giải thích bài tập</summary>

**Bài 1.**

- Eligible: 3; mature: 2, gồm J và L; notMature: 1, là K.
- J có hạn `600`; L có hạn `700`; K có hạn `1100`, vượt `1000`.
- Tỷ lệ hoàn thành đã quan sát của cohort mature là `1/2 = 50%`. L là `missing`, không tự gọi là bỏ game hoặc đã chơi 0 giây.
- Nếu K hoàn thành sớm tại 700, K vẫn chưa thuộc cohort mature trong cách so sánh cố định này. Có thể mô tả kết quả sớm ở nhóm riêng, không thay đổi cửa sổ tùy kết quả.
- Không dùng `1/3` hoặc `2/3` để trả lời câu hỏi “tỷ lệ sau đủ 600 giây” ở mốc hiện tại.

**Bài 2.**

- Hợp pause của U1 là `[20,60)`, dài 40. U1 có `100 − 40 = 60` giây.
- U2 cắt ở finish 300 thành `[200,300)`; trừ 10 giây pause, còn 90.
- Tổng đến finish: `60 + 90 = 150` giây; thời gian lịch là `300`.
- Đoạn sau checkpoint: `[220,300)` dài 80, trừ `[240,250)` dài 10, còn `70` giây.
- Pause trùng không thay đổi hợp khoảng, nên kết quả giữ nguyên.
- Nếu U2 bắt đầu 90, hai phiên chồng nhau. Mã từ chối report, không chọn một cách cộng tùy tiện. Muốn hỗ trợ nhiều thiết bị đồng thời cần một mô hình khác, không chỉ bỏ assertion.

**Bài 3.**

1. Bản đầu: V đủ cửa sổ nhưng chưa nhận finish, outcome `missing` với ba mốc đã tin cậy. Bản nhận đến 1200: `finished`; active đến finish là 200.
2. Không. Giống ID và cùng nội dung nghiệp vụ là truyền lại; giờ nhận khác không tạo một hành động mới.
3. `data_issue`; không chọn thời điểm 200 hay 210 tùy kết quả mong muốn. Theo chính sách của mã, giữ mẫu số nhưng giữ lại prefix mốc.
4. Chưa. `result_view` không phải nguồn xác nhận tiến trình. Chuỗi đến checkpoint vẫn hợp lệ nhưng chưa có finish; ở cohort mature là `missing`.

**Bài 4.**

Một đáp án phù hợp:

- Quan sát: mở menu ba lần; chưa có action commit trong khoảng đã ghi.
- Tự báo: không rõ trạng thái tưới; không suy từ đó rằng mọi chữ đều không đọc được.
- Giả thuyết 1: state đã khôi phục đúng nhưng UI chỉ có animation thoáng qua nên trạng thái lâu dài không rõ.
- Giả thuyết 2: UI đọc state cũ sau load hoặc cây thực sự chưa được khôi phục.
- Trước tiên kiểm tra nguồn trạng thái/load; nếu đúng, thử thêm nhãn/icon trạng thái tưới bền và nhất quán.
- Tái hiện trên bản export, rồi đánh giá tác vụ quay lại bằng phương thức điều khiển/hiển thị phù hợp. Ghi nhận người chơi giải thích được trạng thái, không chỉ popup đã render.
- Không đồng thời đổi luật tưới, vị trí cây, menu và phần thưởng rồi quy mọi thay đổi cho một nhãn.

**Bài 5.**

- Tổng exposure: `60 + 60 + 30 + 100 = 250` giây.
- Trung vị của hai trường hợp hoàn thành: `60` giây.
- Không đại diện cho tất cả: một người dừng trước đó, một người mất dấu; người đã hoàn thành là nhóm có điều kiện.
- `2/250 = 0,008` trên giây là một tỷ số sự kiện/exposure mô tả với đơn vị nghịch đảo thời gian, không phải xác suất 0,8% hay 80%. Bài không dùng nó để suy ra đường phân phối.
- Không tự giả định G mất dấu độc lập với khó khăn. Có thể lỗi logging, chơi offline, hành vi liên quan nhiệm vụ hoặc nguyên nhân khác. Cần điều tra và chọn phương pháp phù hợp.
- `2/4 = 50%` là tỷ lệ hoàn thành đã quan sát trong bốn hành trình ở dữ kiện cho trước, chưa phải ước lượng xác suất dài hạn.

**Bài 6.**

Nhánh A:

- Eligible `9`, mature `8`, notMature `1` giữ nguyên.
- E là `finished` trong `rows` nhưng vẫn ở nhóm chưa đủ cửa sổ.
- Exposure E đến 840: `840 − 700 − 30 = 110`.
- Trung vị active của cohort mature vẫn `195`. Không đưa E vào cohort ấy chỉ vì kết thúc sớm.

Có thể kiểm thử sau phần chương trình chính:

```javascript
const early = evaluate(registry, [
  ...raw,
  event("E",3,"checkpoint",820,"e1",821),
  event("E",4,"finish_commit",840,"e1",841)
]);
assert.equal(early.eligible,9);
assert.equal(early.mature,8);
assert.equal(early.notMature,1);
assert.equal(early.rows.find(r=>r.id==="E").outcome,"finished");
assert.equal(early.rows.find(r=>r.id==="E").finishActiveSeconds,110);
assert.equal(early.finishedOnlyActiveMedian,195);

const r2 = copy(registry);
r2.find(r=>r.id==="F").withdrawn=true;
const withdrawnF = evaluate(r2,raw);
assert.equal(withdrawnF.eligible,8);
assert.equal(withdrawnF.mature,7);
assert.equal(withdrawnF.matureOutcomes.finished,1);
assert.deepEqual(withdrawnF.funnel,[7,5,5,3,1]);
assert.equal(withdrawnF.rows.some(r=>r.id==="F"),false);
```

Nhánh B loại F ở mọi phép tổng hợp và chi tiết rows trong report mới. Mã không xóa raw event khỏi kho lưu, không thu hồi báo cáo cũ, không xóa recording/backup và không gửi yêu cầu đến một dịch vụ thật. Những phần đó cần quy trình riêng theo phạm vi quyền sử dụng đã thống nhất.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao registry chỉ lấy từ `launch_ready` không trả lời đủ câu hỏi từ lần mở đầu?
2. Một người chơi ba phiên có được tính thành ba người độc lập không?
3. Vì sao hiển thị kết quả và gameplay hoàn thành là hai sự kiện khác?
4. Tổng thời gian lịch và exposure khác nhau như thế nào ở trường hợp A?
5. Trung vị trong số người hoàn thành cần đi kèm thông tin gì?
6. Khi G có finish đến muộn, điều gì thay đổi và điều gì không đổi?
7. Người tự chọn dừng khác người rút quyền dùng dữ liệu ra sao?
8. Mã kiểm thử chạy hết có đủ chứng minh trò chơi dễ hiểu và dễ tiếp cận không?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Nó bỏ mất người đã ghi danh nhưng không vào được trạng thái phát event; mẫu số bị chọn theo thành công kỹ thuật ban đầu.
2. Không. Phiên là phần của hành trình; nhiều lượt của cùng người cũng có liên quan. Cần đơn vị và cách phân tích phù hợp.
3. UI có thể hiện sớm, hiện lại hoặc lỗi. Mốc gameplay phải đến từ trạng thái đã commit; UI chỉ trình bày sự thật đó.
4. A hoàn thành sau 400 giây lịch nhưng chỉ có 180 giây sẵn sàng đã ghi, do khoảng giữa phiên và pause. Thời gian sau finish không được cộng vào thời gian đến mốc.
5. Số người đủ điều kiện, số hoàn thành, các outcome chưa hoàn thành/mất dấu, cửa sổ, build, định nghĩa exposure và giới hạn chọn người.
6. Bằng chứng nhận được và bản phân tích mới thay đổi; bản dựng không đổi, report đóng băng cũ không tự sửa. Không gọi đó là tác động của thiết kế.
7. Dừng lượt là outcome theo giao thức và có thể giữ phần dữ liệu được cho phép. Rút quyền dùng dữ liệu tác động phạm vi sử dụng/xóa theo quy trình; ví dụ loại toàn bộ hành trình khỏi report mới.
8. Không. Nó chỉ kiểm tra hợp đồng mô hình và số học tổng hợp. Cần kiểm tra engine/export, input, font/UI/audio và nghiên cứu phù hợp với người chơi thật, không thổi thành chứng nhận.

</details>

## Checklist nghiệm thu

- [ ] Ghi trước câu hỏi, đơn vị hành trình, build, tuyến nội dung, cửa sổ theo dõi và hai mốc chốt dữ liệu; không đổi mẫu số vì kết quả đẹp hơn.
- [ ] Registry có nguồn độc lập với launch; kiểm thử người đã ghi danh nhưng không có telemetry vẫn thuộc mẫu số đủ điều kiện.
- [ ] Loại đúng no-consent/withdrawn theo chính sách; báo cáo phạm vi loại bỏ mà không tự gọi mã định danh là dữ liệu ẩn danh.
- [ ] Mọi mốc tiến trình do nguồn gameplay đã commit xác nhận; mở kết quả, xem hướng dẫn hoặc truyền lại không sinh thêm hoàn thành.
- [ ] Hồi quy ID xung đột, seq gap và mốc sai thứ tự; outcome dữ liệu lỗi không bị âm thầm xóa khỏi cohort.
- [ ] Tách nhóm đủ/chưa đủ cửa sổ độc lập với kết quả; hoàn thành sớm của E không tự đổi mẫu số mature.
- [ ] Kiểm tra đồng hồ/phiên/pause, từ chối phiên chồng nhau và hợp các pause trước khi trừ; A cho đúng 180 giây ready và 400 giây lịch đến finish.
- [ ] Funnel và bảng outcome cùng đối soát mẫu số; fixture cho đúng [8,6,6,4,2] và tổng tám outcome mature.
- [ ] Đặt nhãn tổng exposure và trung vị chỉ trong người hoàn thành; không đổi 250 giây sau checkpoint thành xác suất hoặc suy mất dấu là kiểm duyệt độc lập.
- [ ] Bản phân tích nhận finish G đến muộn có cutoff/phiên bản riêng; report cũ không tự đổi và không được mô tả chênh lệch ấy là tác động thiết kế.
- [ ] Mỗi nhận định trải nghiệm ghi rõ quan sát, giả thuyết và bước kiểm tra lại; người tham gia có quyền nghỉ/dừng, không bị ép hoàn thành.
- [ ] Trước áp dụng thật, kiểm tra bản export, input/save/UI và quyền xem/thu hồi dữ liệu; báo riêng những gì chưa chạy trên engine, thiết bị hoặc người thật, không tuyên bố chứng nhận tiếp cận.

## Tài liệu tham khảo

Các nguồn dưới đây đã được mở kiểm tra khi biên soạn. Khóa phiên bản engine/dịch vụ theo dự án; đường dẫn `stable` và dịch vụ trực tuyến có thể thay đổi. Dữ kiện Nhà kính nhỏ, bộ phân tích, hằng số 500/900/1000 và mọi kết quả kiểm thử là mô hình tự xây dựng của bài, không phải dữ liệu thực nghiệm hay quy tắc bắt buộc từ các nguồn.

1. [Unity Analytics — Funnels](https://docs.unity.com/en-us/analytics/funnels/funnels): vai trò của các bước có thứ tự, số người và thời gian chuyển bước. Bài không gọi SDK hoặc dùng tài khoản Unity.
2. [GOV.UK — Getting informed consent for user research](https://www.gov.uk/service-manual/user-research/getting-users-consent-for-research): đồng thuận có thông tin, tính tự nguyện và phạm vi tham gia.
3. [GOV.UK — Using moderated usability testing](https://www.gov.uk/service-manual/user-research/using-moderated-usability-testing): câu hỏi, nhiệm vụ, quan sát và điều phối nghiên cứu.
4. [GOV.UK — Managing user research data and participant privacy](https://www.gov.uk/service-manual/user-research/managing-user-research-data-participant-privacy): tối thiểu hóa, quyền dùng và bảo vệ dữ liệu nghiên cứu. Không thay thế tư vấn quy trình pháp lý theo dự án.
5. [NIST — Censoring](https://www.itl.nist.gov/div898/handbook/apr/section1/apr131.htm): phân biệt biết thời điểm sự kiện với chỉ có giới hạn quan sát. Không suy ra mất dấu người chơi là kiểm duyệt độc lập.
6. [NIST — Randomized block designs](https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm): ý tưởng kiểm soát biến thiên theo nhóm trước khi so sánh yếu tố quan tâm.
7. [W3C WAI — Involving Users in Evaluating Web Accessibility](https://www.w3.org/WAI/test-evaluate/involving-users/): phối hợp đánh giá có người dùng và tiêu chuẩn, cùng giới hạn khái quát. Phạm vi nguồn là Web.
8. [Godot — Debugger panel](https://docs.godotengine.org/en/stable/tutorials/scripting/debug/debugger_panel.html): chẩn đoán lỗi và profiler, phục vụ đường bằng chứng kỹ thuật chứ không thay cho đánh giá trải nghiệm.
