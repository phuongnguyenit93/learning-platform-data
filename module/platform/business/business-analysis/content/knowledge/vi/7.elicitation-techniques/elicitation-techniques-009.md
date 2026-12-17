# Dùng prototype và ví dụ minh họa để làm rõ nhu cầu chưa diễn đạt được

Người dùng có thể biết một việc đang khó nhưng chưa diễn đạt được thành yêu cầu. Câu “tôi cần biết phiếu đang ở đâu” có thể nói về trạng thái, người đang giữ việc, lý do chờ hoặc hành động cần làm tiếp. Khi chỉ hỏi thêm bằng lời, các bên có thể tiếp tục dùng cùng một từ với những hình dung khác nhau. Một mẫu thử và tình huống cụ thể giúp biến hình dung thành điều có thể xem, thao tác và phản hồi.

Bài học thuộc chương **Kỹ thuật khảo sát** của module **BUSINESS_ANALYSIS**. Prototype hỗ trợ phát hiện nhu cầu trước khi chốt BPMN, DMN, đặc tả, tiêu chí nghiệm thu hoặc phương án giải pháp. Kết quả cần được liên kết với quy tắc, dữ liệu, trách nhiệm và cách đánh giá giá trị, thay vì chỉ lưu thành một bộ màn hình đẹp.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Chọn dạng prototype và ví dụ phù hợp với câu hỏi cần làm rõ.
- Viết giả thuyết, nhiệm vụ thử và dấu hiệu quan sát trước khi tạo mẫu.
- Phân biệt phản hồi sở thích với bằng chứng về công việc và nhu cầu.
- Kiểm tra quy tắc, trạng thái và ngoại lệ qua mẫu mà không tự thay chính sách.
- Chuyển phát hiện thành yêu cầu, câu hỏi mở hoặc quyết định có truy vết.

## 2. Prototype là một mô hình để học điều gì đó

Prototype, hay mẫu thử, là cách thể hiện một phần ý tưởng để nhóm tìm hiểu và kiểm tra. Nó có thể là phác thảo giấy, chuỗi màn hình, bảng trạng thái, mẫu bấm được hoặc mô phỏng một luồng có điều phối. Mức chi tiết phải phục vụ câu hỏi hiện tại.

GOV.UK Service Manual mô tả các dạng từ phác thảo đến mẫu tương tác bằng mã và khuyến khích chọn dạng phù hợp với nhu cầu thử. Mẫu giúp khám phá ý tưởng; việc trông giống sản phẩm thật chưa chứng minh nó có đủ đặc tính để vận hành như sản phẩm. [Nguồn: GOV.UK – Making prototypes](https://www.gov.uk/service-manual/design/making-prototypes).

Trong bài học này, mẫu và dữ liệu đều phục vụ khảo sát. Nút “Gửi” chỉ mô phỏng kết quả trong tình huống đã nêu, không gửi giao dịch thật hoặc tạo quyền phê duyệt ngoài phạm vi.

### 2.1. Mẫu giúp làm rõ điều người dùng khó diễn đạt ra sao?

| Phát biểu ban đầu | Điều có thể vẫn chưa rõ | Cách thể hiện để tìm hiểu |
|---|---|---|
| “Tôi muốn theo dõi phiếu.” | Cần biết trạng thái, người giữ việc hay hành động tiếp theo? | Thẻ phiếu với các cách trình bày thông tin khác nhau. |
| “Thông báo phải rõ.” | Người gửi cần nhận biết thiếu gì và bổ sung ở đâu? | Mẫu trả lại và nhiệm vụ xác định bước tiếp theo. |
| “Báo cáo phải đầy đủ.” | Ai quyết định gì, từ số liệu nào và khi nào? | Một bảng kết quả với trường, định nghĩa và tình huống sử dụng. |
| “Cần tránh hoàn trùng.” | Trùng lần nhận, trùng yêu cầu hay trùng giao dịch? | Chuỗi yêu cầu và kết quả trước/sau từng lần nhận. |
| “Trạng thái giao phải đúng.” | Đúng theo sự kiện xảy ra, thứ tự nhận hay nguồn đối soát nào? | Dòng sự kiện của một vận đơn có bản gửi lại và đến muộn. |

Mẫu làm lộ khác biệt; nó không tự phân xử mọi bất đồng. Nếu người dùng đề nghị trái quy tắc có hiệu lực, cần phân tích và đúng quyền quyết định. Không thể dùng số người thích một mẫu để thay chính sách.

## 3. Viết câu hỏi trước khi vẽ màn hình

Một vòng thử nên có cấu trúc:

```text
Nhu cầu hoặc khoảng trống
          ↓
Câu hỏi cần trả lời
          ↓
Giả thuyết và điều kiện của tình huống
          ↓
Mẫu tối thiểu đủ để quan sát
          ↓
Nhiệm vụ, người tham gia và bằng chứng
          ↓
Phát hiện, quyết định và việc tiếp theo
```

Ví dụ câu hỏi: “Khi phiếu bị trả lại, người gửi có biết mình cần bổ sung trước khi phiếu được chọn cấp không?” Giả thuyết có thể là hiển thị trạng thái và hành động tiếp theo giúp người gửi hiểu đúng. Đây chưa phải kết luận; cần quan sát họ thực hiện nhiệm vụ.

### 3.1. Phiếu chuẩn bị một vòng thử

| Thành phần | Nội dung cần ghi |
|---|---|
| Câu hỏi | Điều chưa biết ảnh hưởng yêu cầu hoặc lựa chọn nào? |
| Giả thuyết | Cách thể hiện nào có thể giải quyết, vì sao? |
| Điều đã biết | Quy tắc, dữ kiện và ràng buộc phải giữ. |
| Phạm vi mẫu | Màn hình, bước hoặc trạng thái nào được mô phỏng? |
| Phần giả lập | Điều gì do người điều phối chuyển thay hoặc chưa có xử lý thật? |
| Người tham gia | Vai trò nào có trải nghiệm liên quan, giới hạn đại diện? |
| Nhiệm vụ | Mục tiêu người tham gia cần hoàn thành, không nêu sẵn đường bấm. |
| Bằng chứng | Hành vi, cách hiểu, điểm mắc và thông tin cần kiểm tra. |
| Quyết định sau thử | Giữ, sửa, bỏ, thử tiếp hay trình người có quyền? |

“Xem người dùng có thích không” quá rộng để dẫn đến yêu cầu. “Kiểm tra người gửi có nhận ra việc cần bổ sung và không hiểu nhầm là đang chờ giám đốc” cụ thể hơn.

## 4. Chọn dạng mẫu theo điều cần kiểm tra

| Dạng | Hữu ích khi muốn hiểu | Giới hạn cần nêu |
|---|---|---|
| Phác thảo giấy hoặc sơ đồ | Thông tin chính, trình tự, trách nhiệm và cách gọi. | Chưa phản ánh thao tác, độ trễ hoặc nhập dữ liệu thật. |
| Chuỗi màn hình theo tình huống | Trạng thái trước/sau, thông báo và bước tiếp theo. | Kết quả có thể được chuyển thủ công theo kịch bản. |
| Mẫu bấm được | Tìm hành động, điều hướng, cấu trúc thông tin. | Có thể chỉ đi được một số đường, không kiểm tra đầu vào tùy ý. |
| Mẫu cho nhập và phản hồi | Trải nghiệm nhập, phản hồi lỗi và chuyển trạng thái. | Có thể chưa có hệ thống sau, nhật ký hoặc tích hợp thật. |
| Mô phỏng quy trình hoặc dữ liệu | Bàn giao, quyết định, sự kiện trùng/sai thứ tự và kết quả. | Chưa chứng minh độ tin cậy, tải hoặc khả năng khôi phục trong vận hành. |

Không có dạng luôn tốt nhất. Nếu câu hỏi là người dùng hiểu nhãn “đang bổ sung” thế nào, một phác thảo có thể đủ cho vòng đầu. Nếu cần xem người dùng nhập số tiền có phần lẻ và sửa lỗi ra sao, mẫu chỉ có điểm bấm định sẵn sẽ hạn chế bằng chứng.

Độ chi tiết hình ảnh khác độ đầy đủ hành vi. Mẫu đẹp có thể chỉ mô phỏng luồng thuận; bản đơn giản có thể thể hiện đúng các điều kiện và ngoại lệ. Cần chọn mức đủ để trả lời câu hỏi, tránh làm nhóm tưởng chi tiết chưa thống nhất đã trở thành cam kết.

### 4.1. Khi người điều phối đóng vai hệ thống

Có thể dùng thẻ giấy hoặc màn hình do người điều phối chuyển theo đầu vào để thử một quy trình. Cần chuẩn bị quy tắc chuyển và nói rõ giới hạn mô phỏng. Người điều phối không được tùy ý giúp một người dễ hơn người khác rồi coi kết quả là bằng chứng của mẫu.

Nếu người tham gia đi vào nhánh chưa có, ghi đó là giới hạn của mẫu hoặc một phát hiện về nhu cầu, tùy tình huống. Không tự coi việc không bấm được là người dùng không biết làm; cũng không tự thêm phản hồi ngoài kịch bản mà không ghi lại.

## 5. Ví dụ minh họa phải có đầu vào và kết quả tách biệt

Một tình huống cần có vai trò, mục tiêu, dữ liệu đầu vào, trạng thái ban đầu và điều kiện liên quan. Dữ liệu nên đủ giống công việc để người tham gia hiểu, nhưng có thể hoàn toàn giả lập.

Chuẩn bị hai phần:

- **Đề cho người tham gia:** bối cảnh và mục tiêu cần hoàn thành, không tiết lộ đường thao tác.
- **Bản cho người điều phối:** quy tắc, trạng thái mong đợi, dấu hiệu cần quan sát và các nhánh đã chuẩn bị.

Một lời giao nhiệm vụ tốt nêu mục tiêu, chẳng hạn “Phiếu của anh/chị bị trả lại; hãy tìm hiểu việc cần làm và tiếp tục đến bước có thể gửi lại.” Câu “bấm nút Bổ sung ở góc phải” đã chỉ sẵn hành động nên không kiểm tra được khả năng tìm bước tiếp theo.

GOV.UK cũng khuyến nghị dùng nhiệm vụ rõ, phù hợp với người tham gia và tránh gợi đường thực hiện; quan sát thao tác cùng cách họ diễn đạt suy nghĩ để hiểu điểm gây khó. [Nguồn: GOV.UK – Using moderated usability testing](https://www.gov.uk/service-manual/user-research/using-moderated-usability-testing).

### 5.1. Dùng ca phân biệt, không chỉ ca thành công

Hai ca chỉ khác một điều kiện giúp nhóm thấy yếu tố nào làm kết quả thay đổi. Ví dụ cùng 20 triệu đồng nhưng một phiếu đủ chứng từ, một phiếu thiếu; hoặc hai phiếu đủ chứng từ có số tiền 19.999.999 và 20.000.000 đồng.

Nếu chỉ dùng số tiền tròn xa ngưỡng và đủ hồ sơ, mẫu có thể trông hợp lý trong khi bỏ sót thứ tự kiểm tra hoặc đúng mốc. Một bộ ca nhỏ được chọn theo quy tắc có thể làm rõ nhiều hơn một bộ giao diện dài chỉ có luồng thuận.

## 6. Tình huống chính: mẫu xử lý phiếu chi

### 6.1. Quy tắc bắt buộc

1. **Trước tiên kiểm tra số tiền là số nguyên dương**, theo đơn vị đồng.
2. Nếu hợp lệ nhưng thiếu chứng từ, **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Nếu hợp lệ và đủ chứng từ: **trưởng bộ phận** duyệt dưới 20.000.000 đồng; **giám đốc** duyệt từ 20.000.000 đồng.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Tiêu chí chi tiết chứng từ và quyền xác nhận đủ chưa có trong dữ kiện. Với mẫu minh họa dưới đây, tình trạng đủ/thiếu là đầu vào của kịch bản do người kiểm tra xác nhận trong tình huống, không phải mẫu đã có cơ chế tự kiểm tra hồ sơ thật.

### 6.2. Mẫu có vấn đề để thảo luận

Giả sử bản v0.1 mô phỏng việc ghi nhận cấp giám đốc ngay khi thấy số tiền 25 triệu đồng, dù chứng từ thiếu:

```text
PHIẾU P-25 – MẪU KHẢO SÁT v0.1
Số tiền:          25.000.000 đồng
Chứng từ:         Thiếu
Cấp đã chọn:      Giám đốc
Trạng thái:       Chờ duyệt
Hành động:        [Bổ sung sau]   [Theo dõi]
```

Vấn đề không chỉ là nhãn. Theo giả định của v0.1, mẫu đã chọn cấp trước khi đủ điều kiện, trái quy tắc. Người dùng có thể nghĩ người duyệt đang chịu trách nhiệm xử lý, trong khi hồ sơ cần quay về người gửi.

Mẫu này là ví dụ lỗi dùng trong bài, không phải phương án được phép triển khai. Phản hồi “trông nhanh” không làm hành vi đó trở nên phù hợp.

### 6.3. Hướng sửa để thử tiếp

```text
PHIẾU P-25 – MẪU KHẢO SÁT v0.2
Số tiền:          25.000.000 đồng – hợp lệ
Chứng từ:         Cần bổ sung
Trạng thái:       Trả lại bổ sung
Cấp duyệt:        Chưa chọn
Việc cần làm:     Bổ sung theo nội dung kiểm tra
Hành động:        [Xem phần còn thiếu]   [Bổ sung]
```

Ở v0.2, cấp chưa được ghi nhận và chưa tạo lượt vào hàng chờ duyệt. Khi người kiểm tra xác nhận đủ theo kịch bản, mới chuyển bước chọn cấp và với 25 triệu đồng sẽ là giám đốc. Người gửi tải một tệp lên chưa tự chứng minh đủ chứng từ nếu cơ chế nghiệp vụ vẫn cần kiểm tra.

Nội dung cụ thể của phần thiếu còn phải được chủ tiêu chí xác nhận. Nếu mẫu chỉ có nhãn chung như trên, nó có thể giúp thử sự phân biệt trạng thái và bước tiếp theo, nhưng chưa đủ để kết luận người dùng hiểu chính xác tài liệu cần nộp. Cần nêu giới hạn này và làm vòng có nội dung đủ thực tế khi tiêu chí đã rõ.

### 6.4. Bảng chuyển trạng thái để giữ mẫu nhất quán

| Đầu vào/điều kiện | Phản hồi mô phỏng | Điều không được tạo trước |
|---|---|---|
| Số tiền không phải số nguyên dương | Báo số tiền không hợp lệ, yêu cầu sửa. | Chưa chọn cấp và chưa vào hàng chờ duyệt. |
| Số tiền hợp lệ, thiếu chứng từ | Trả lại bổ sung với thông tin phù hợp. | Chưa chọn cấp và chưa vào hàng chờ duyệt. |
| Số tiền hợp lệ, đủ chứng từ, dưới 20 triệu | Chọn trưởng bộ phận. | Không chọn giám đốc theo cùng quy tắc. |
| Số tiền hợp lệ, đủ chứng từ, từ 20 triệu | Chọn giám đốc. | Không bỏ đúng mốc 20 triệu. |

Bảng là đầu vào cho mẫu và kiểm chứng, chưa thay toàn bộ DMN hoặc BPMN của giải pháp. Khi mẫu thay đổi, kiểm tra những nhánh này trước khi tiếp tục lấy phản hồi về giao diện.

## 7. Điều phối phiên để nhu cầu được bộc lộ

Giải thích phạm vi mẫu, dữ liệu giả lập và cách ghi nhận đã thống nhất. Giao nhiệm vụ bằng ngôn ngữ công việc, rồi quan sát. Có thể mời người tham gia nói suy nghĩ, nhưng tránh hướng dẫn mỗi lần họ dừng.

Câu hỏi đào sâu phù hợp:

- “Anh/chị đang hiểu trạng thái này có nghĩa gì?”
- “Anh/chị kỳ vọng điều gì xảy ra sau hành động đó?”
- “Thông tin nào còn thiếu để tiếp tục?”
- “Trong công việc thật, ai sẽ làm bước anh/chị vừa mô tả?”
- “Điều gì trong tình huống khiến anh/chị chọn cách đó?”

Nếu phải trợ giúp để người tham gia đi tiếp, ghi thời điểm, nội dung trợ giúp và phần kết quả có phụ thuộc nó. Một nhiệm vụ hoàn thành sau khi BA chỉ đường không có cùng ý nghĩa với hoàn thành tự lực.

### 7.1. Chọn người theo câu hỏi

Người gửi phù hợp để xem họ hiểu phản hồi và tiếp tục bổ sung ra sao. Người kiểm tra phù hợp với bước xác nhận hồ sơ. Người duyệt giúp xem hàng chờ và thông tin quyết định; chủ quy tắc xác nhận điều kiện nghiệp vụ. Kỹ thuật xem xét khả năng thực hiện và nguồn sự kiện.

Không dùng một người quản lý thay cho mọi nhóm chỉ vì họ biết quy trình. Cũng không suy một vài người tham gia đại diện thống kê cho toàn bộ người dùng. Ghi cách chọn và phần bối cảnh chưa được bao phủ.

### 7.2. Khi so hai cách thể hiện

Giữ tình huống và mục tiêu đủ tương đương để biết khác biệt liên quan đến mẫu nào. Nếu cùng người xem liên tiếp, họ có thể học từ mẫu đầu; cần ghi thứ tự và xem tác động, hoặc thay đổi thứ tự giữa các phiên khi phù hợp.

Không gọi một so sánh nhỏ có điều phối là bằng chứng chắc chắn về tỷ lệ thành công toàn hệ thống. Kết quả có thể chỉ ra vấn đề và hướng sửa; muốn ước lượng rộng hơn cần thiết kế thu thập và phân tích phù hợp.

## 8. Phân tích phản hồi: từ điều quan sát đến nhu cầu

| Loại phản hồi | Ví dụ | Cách dùng |
|---|---|---|
| Hành vi quan sát | Người gửi tìm ở hàng chờ duyệt dù phiếu đang bổ sung. | Phân tích trạng thái, nhãn và thông tin trách nhiệm. |
| Cách hiểu được nói ra | “Tôi tưởng giám đốc đang xem rồi.” | Đối chiếu nguyên nhân hiển thị, kiểm tra với nhiệm vụ khác. |
| Sở thích | “Tôi thích nút màu xanh hơn.” | Hỏi tác động đến công việc; chưa tự thành yêu cầu bắt buộc. |
| Đề xuất | “Cho gửi thẳng giám đốc.” | Tìm nhu cầu, kiểm tra quy tắc và quyền thay đổi. |
| Khoảng trống mẫu | Nhánh bổ sung lần hai chưa làm được. | Ghi giới hạn, quyết định có cần mô phỏng để trả lời câu hỏi hiện tại không. |
| Vấn đề nghiệp vụ | Chưa ai thống nhất người xác nhận đủ hồ sơ. | Mở câu hỏi trách nhiệm, không che bằng một nút tự động. |

Một nhu cầu rút ra có thể là: “Người gửi cần phân biệt phiếu đang chờ mình bổ sung với phiếu đang chờ người duyệt.” Một yêu cầu dự thảo có thể diễn đạt trạng thái và hành động tương ứng, rồi được xem xét với các bên. Không tự viết “nút phải ở góc phải màu xanh” nếu bằng chứng mới chỉ nói về việc không biết bước tiếp theo.

Mỗi phát hiện nên liên kết với phiên, vai trò, phiên bản, nhiệm vụ, dữ kiện, cách diễn giải và việc tiếp theo. Nếu suy luận còn yếu, ghi thành giả thuyết để thử tiếp thay vì gắn nhãn “đã xác nhận”.

## 9. Chuyển kết quả sang mô hình, yêu cầu và cách đo

Phát hiện về ai làm gì đi vào BPMN và ma trận trách nhiệm; phát hiện về điều kiện đi vào quy tắc DMN; phát hiện về mã và dấu thời gian đi vào yêu cầu dữ liệu; phát hiện về hành vi quan sát được giúp viết tiêu chí chấp nhận. Mẫu giữ vai trò minh họa và truy vết phiên bản.

Ví dụ tiêu chí dự thảo: “Với số tiền nguyên dương và chứng từ thiếu, hiển thị phiếu cần bổ sung cùng hành động phù hợp; chưa chọn cấp duyệt hoặc tạo lượt chờ duyệt.” Nội dung về chứng từ thiếu cụ thể phải dựa trên tiêu chí đã được đúng người xác nhận.

Hai chỉ số vận hành có thể đề xuất:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Cần thống nhất giờ liên tục hay giờ làm việc, gửi lại, dữ liệu thiếu và phiếu còn chờ. Phiếu thiếu điều kiện vẫn bị định tuyến là vi phạm tiếp nhận, ghi riêng. Nếu mẫu số bằng 0 thì không có tập để đánh giá, không mặc định sai cấp 0%.

Thời gian người dùng bấm trên mẫu không phải thời gian chờ duyệt trong vận hành. Màn hình hiện con số giả lập cũng chưa chứng minh nguồn dữ liệu đã có. Thiếu mốc bắt đầu xử lý thì chưa tính được chờ theo công thức; không dùng thời điểm quyết định cuối thay vào mà giữ nguyên nghĩa.

## 10. Bài thực hành: thiết kế một vòng thử có giới hạn rõ

### 10.1. Đề bài

Bạn cần làm rõ người gửi có phân biệt trạng thái và biết bước tiếp theo không. Chỉ có một phiên với đại diện người gửi và một phiên xác nhận nghiệp vụ. Mẫu là chuỗi màn hình do người điều phối chuyển theo kịch bản, chưa có lưu giao dịch hoặc tích hợp. Chưa có tiêu chí chi tiết chứng từ ngoài cờ đủ/thiếu của dữ liệu giả lập.

Dùng quy tắc mục 6 và các ca:

| Ca | Số tiền (đồng) | Chứng từ | Mục đích phân biệt |
|---|---:|---|---|
| A01 | 0 | Đủ | Điều kiện số tiền. |
| A02 | 1.000.000,5 | Đủ | Số tiền có phần lẻ. |
| A03 | 20.000.000 | Thiếu | Chứng từ trước chọn cấp. |
| A04 | 19.999.999 | Đủ | Phía dưới mốc. |
| A05 | 20.000.000 | Đủ | Đúng mốc. |

Dấu chấm phân tách hàng nghìn, dấu phẩy biểu thị thập phân; A02 không nguyên. A03 và A05 là hai ca khác nhau, không cộng gộp hoặc mặc định cùng một phiếu đã được bổ sung.

Phản hồi giả lập sau khi xem v0.1 gồm:

- U1: “Tôi nghĩ có tên giám đốc nghĩa là phiếu đang chờ giám đốc.”
- U2: “Tôi không biết phần chứng từ thiếu cụ thể là gì.”
- U3: “Cứ cho gửi đi rồi bổ sung sau cho nhanh.”
- U4: “Tôi thích màu của mẫu này.”

Yêu cầu:

1. Viết câu hỏi cần thử, giả thuyết và giới hạn mẫu.
2. Soạn hai nhiệm vụ không chỉ sẵn đường bấm, một về phiếu bị trả lại và một về theo dõi sau khi đủ điều kiện.
3. Xác định kết quả A01–A05 và trạng thái trước/sau tương ứng.
4. Phân loại U1–U4, viết nhu cầu hoặc câu hỏi mở phù hợp cho mỗi phản hồi.
5. Đề xuất hai thay đổi mẫu và hai điều chưa thể chứng minh trong vòng này.
6. Viết một phát hiện có truy vết cùng việc đưa vào yêu cầu hoặc trình quyết định.

### 10.2. Tự đối chiếu

Câu hỏi có thể là người gửi có hiểu mình phải bổ sung và phiếu chưa vào hàng chờ duyệt không. Giả thuyết là tách trạng thái cùng hành động tiếp theo giúp phân biệt trách nhiệm. Mẫu chỉ kiểm tra cách hiểu và hành trình mô phỏng; chưa có dữ liệu thật, xử lý tệp, nhật ký hoặc nội dung tiêu chí chi tiết.

Nhiệm vụ tham khảo: “Phiếu của anh/chị bị trả lại. Hãy xác định tình trạng hiện tại và bước anh/chị cần làm tiếp.” Nhiệm vụ thứ hai: “Sau khi được thông báo phiếu đã đủ điều kiện, hãy tìm xem phiếu đang được chuyển đến đâu và điều gì chưa xảy ra.” Không yêu cầu bấm tên nút hoặc đọc trước đáp án quy tắc.

| Ca | Kết quả đúng | Hệ quả trong mẫu |
|---|---|---|
| A01 | Số tiền không hợp lệ. | Phản hồi để sửa; chưa chọn cấp. |
| A02 | Số tiền không hợp lệ vì có phần lẻ. | Không tự làm tròn; chưa chọn cấp. |
| A03 | Trả lại bổ sung. | Chưa chọn cấp, chưa tạo lượt chờ duyệt. |
| A04 | Chuyển trưởng bộ phận. | Có trạng thái định tuyến phù hợp; chưa có nghĩa đã đồng ý chi. |
| A05 | Chuyển giám đốc. | Đúng mốc từ 20 triệu; chưa có nghĩa đã đồng ý chi. |

U1 là cách hiểu cần đối chiếu với nhãn và trạng thái; nhu cầu có thể là phân biệt được chọn cấp với đang chờ hoặc đã quyết định. U2 cho thấy khoảng trống thông tin, nhưng mẫu chưa có tiêu chí cụ thể nên cần chủ quy tắc làm rõ trước vòng thử nội dung. U3 là đề nghị trái thứ tự bắt buộc, cần tìm mục đích và trình quyền nếu xem xét thay đổi; chưa được áp dụng. U4 là sở thích, chưa đủ để quyết định màu hoặc chứng minh công việc được cải thiện.

Hai sửa đổi có thể là bỏ việc chọn cấp khi chứng từ thiếu và tách trạng thái “trả lại bổ sung” khỏi “chờ duyệt”. Có thể bổ sung khu vực hiển thị phần thiếu, nhưng nội dung cụ thể vẫn chờ xác nhận; không tự tạo danh mục chính sách.

Vòng này chưa chứng minh hệ thống thật định tuyến hoặc ghi dữ liệu đúng; chưa chứng minh giảm thời gian chờ, giảm sai cấp hay tất cả người dùng đều hiểu. Không có dữ liệu vận hành để tính các tỷ lệ đó từ năm ca đầu vào.

Một phát hiện tham khảo: “Ở nhiệm vụ xem phiếu trả lại, v0.1, người tham gia U1 hiểu tên giám đốc là đang chờ người đó xử lý. Kết quả cho thấy cách hiển thị có thể làm mờ trách nhiệm bổ sung; cần thử v0.2 không chọn cấp trước đủ điều kiện, với trạng thái và hành động rõ. Yêu cầu hành vi phải giữ quy tắc tiếp nhận; tiêu chí chứng từ chi tiết vẫn là câu hỏi cần người có quyền xác nhận.”

Phát hiện giữ phiên bản, nhiệm vụ, bằng chứng và mức chắc chắn. Nó chưa tự khẳng định mọi người đều hiểu sai hoặc v0.2 đã giải quyết xong trước khi được thử.

## 11. Dùng ví dụ minh họa ở các bài thực hành khác

**Hoàn tiền:** đơn 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Có thể mô phỏng màn hình lịch sử trước/sau từng lần nhận để hỏi người dùng hiểu yêu cầu và giao dịch ra sao. Nếu hai lần hợp lệ hoàn tất và bản trùng không tạo giao dịch mới, tổng hoàn 500.000 đồng, còn 400.000 đồng. Một mẫu hiển thị đúng chưa chứng minh cơ chế xử lý trùng thật đã hoạt động.

**Fit–Gap:** so hai CRM bằng cùng công việc, dữ liệu giả lập và ngoại lệ cần thiết. Phần trình diễn được dựng riêng không tự chứng minh tính năng đã có trong sản phẩm; ghi rõ đó là khả năng đang minh họa, điều kiện cấu hình/tích hợp và bằng chứng cần kiểm tra.

**Nhà cung cấp:** ba hồ sơ độc lập với Fit–Gap phải xét đủ điều kiện trước chấm điểm. Một prototype hấp dẫn chưa bù được bằng chứng điều kiện bắt buộc còn thiếu. Bên chưa chứng minh đủ điều kiện bị loại theo quy tắc của bài, không dựa vào mức người xem thích mẫu.

**API giao hàng:** dùng dòng sự kiện theo mã vận đơn và mã sự kiện để mô phỏng sai thứ tự, trùng hoặc thất lạc. Tách thời điểm xảy ra, nhận và xử lý nếu có; không lấy thứ tự màn hình làm quy tắc trạng thái. Muốn kết luận thiếu cần nguồn kỳ vọng và điều kiện chờ. Mẫu giúp hỏi đúng quy tắc và trách nhiệm khôi phục, chưa chứng minh tích hợp vận hành đáng tin cậy.

## 12. Giữ lịch sử học được qua từng phiên bản

Sau vòng thử, lưu câu hỏi, dữ liệu, phiên bản mẫu, người tham gia theo vai trò, nhiệm vụ, quan sát, diễn giải và quyết định. Nêu thay đổi nào do bằng chứng nào, điều gì còn mở và vòng tiếp theo sẽ kiểm tra gì. Không dùng chữ “đã duyệt” cho mọi phản hồi tích cực.

Trong hồ sơ năng lực BA, có thể lưu một mẫu đơn giản trước–sau cùng đường nối từ phát hiện đến nhu cầu và tiêu chí chấp nhận. Sản phẩm tốt cho thấy mẫu đã giúp tổ chức hiểu và quyết định điều gì, kể cả khi phương án đầu bị bỏ. Số màn hình hoặc độ giống sản phẩm thật chưa thể thay thế kết quả học được đó.