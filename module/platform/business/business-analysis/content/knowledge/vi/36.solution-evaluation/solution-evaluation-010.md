# Trình bày kết luận với bằng chứng, mức chắc chắn và hành động tiếp theo

## 1. Kết luận đánh giá phải giúp người đọc ra quyết định

Sau khảo sát, phân tích dữ liệu hoặc đánh giá một thay đổi, BA thường có nhiều bảng số liệu, ghi chú và ý kiến. Công việc tiếp theo là trình bày điều có thể kết luận, căn cứ của kết luận đó và hành động hợp lý với mức hiểu biết hiện tại.

Trong mô-đun BUSINESS_ANALYSIS, kết luận cần nối được yêu cầu, quy trình BPMN, quy tắc quyết định, kết quả đối soát và giá trị sau thay đổi. Người đọc phải thấy vì sao một khuyến nghị được đưa ra, phần nào đã có bằng chứng và phần nào còn cần kiểm chứng.

Sau bài học, người học có thể:

- Viết kết luận trả lời đúng câu hỏi đánh giá.
- Tách dữ kiện quan sát, diễn giải, giả thuyết nguyên nhân và khuyến nghị.
- Liên kết mỗi nhận định quan trọng với nguồn, phạm vi, phiên bản và giới hạn.
- Diễn đạt mức chắc chắn mà không tự đặt xác suất hoặc che mất dữ liệu chưa rõ.
- Chọn hành động có người phụ trách, thời điểm xem xét và tiêu chí kiểm chứng.
- Trình bày ngắn gọn cho người quyết định nhưng vẫn giữ khả năng truy vết.

**Quy ước:** Những mã bằng chứng, tập số liệu, mốc giờ, cách tổ chức báo cáo và hành động bổ sung trong bài đều là **giả lập hoặc đề xuất để học tập**. Các ca tiếp nhận phiếu, hoàn tiền, Fit-Gap CRM, nhà cung cấp và API giao hàng sử dụng bộ dữ kiện giả lập đã giao. Không xem nội dung là số liệu hay năng lực của một hệ thống thực tế.

Một kết luận tốt không cần làm mọi điều trở nên chắc chắn. Nó cần làm rõ **điều đã biết, điều chưa biết có ảnh hưởng gì và bước tiếp theo nên làm gì**.

Ví dụ so sánh:

| Cách viết | Vấn đề hoặc giá trị |
|---|---|
| “Hệ thống nhìn chung ổn, chỉ còn vài lỗi nhỏ.” | Không có tiêu chí “ổn”, phạm vi hoặc bằng chứng về mức độ lỗi |
| “Đã xác nhận một lần chuyển sai cấp trong 18 phiếu xác định được cấp đầu tiên; còn hai phiếu đủ điều kiện chưa rõ kết quả.” | Nêu được đơn vị, kết quả và khoảng trống dữ liệu |
| “Chắc do người dùng chưa được đào tạo.” | Đưa một cách giải thích thành nguyên nhân khi chưa kiểm chứng |
| “Đề xuất kiểm tra đầu vào, phiên bản quy tắc và đường chuyển cấp trước khi chọn biện pháp sửa.” | Hành động tương ứng với phần chưa biết, chưa khẳng định nguyên nhân |

## 2. Xác định câu hỏi và phạm vi trước khi viết thông điệp chính

### 2.1. Kết luận phải trả lời một câu hỏi cụ thể

Những câu hỏi sau cần các loại bằng chứng khác nhau:

- Quy trình có tuân thủ thứ tự kiểm soát không?
- Phiếu đủ điều kiện có được chuyển đúng cấp không?
- Người có thẩm quyền có xử lý kịp thời không?
- Thay đổi có làm giảm sai cấp hay thời gian chờ không?
- Lợi ích sau thay đổi có đủ để tiếp tục hoặc mở rộng không?

Bằng chứng cho “đã chọn đúng cấp” chưa đủ để trả lời “đã phê duyệt nội dung đúng”. Dữ liệu sau triển khai chưa tự chứng minh một thay đổi đã gây ra lợi ích. Nếu câu hỏi rộng hơn bằng chứng hiện có, BA nên thu hẹp kết luận và nói rõ phần chưa trả lời được.

### 2.2. Giữ nguyên chuẩn nghiệp vụ

Tình huống tiếp nhận phiếu có thứ tự bắt buộc:

1. Trước tiên kiểm tra số tiền là **số nguyên dương**, đơn vị đồng.
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Với phiếu có tiền hợp lệ và đủ chứng từ:
   - Dưới 20 triệu đồng: trưởng bộ phận duyệt.
   - Từ 20 triệu đồng: giám đốc duyệt.

Do đó, một phiếu tiền bằng 0 được chuyển đúng “cấp theo số tiền” vẫn vi phạm bước đầu. Một phiếu thiếu chứng từ được chọn cấp rồi mới trả bổ sung vẫn sai thứ tự. Phiếu đúng 20 triệu đồng, đủ chứng từ, phải chuyển giám đốc.

Cần xác minh chứng từ đủ theo tiêu chí đã thống nhất; tải tệp lên chưa tự chứng minh đủ. Đề bài chưa quy định cách xử lý chứng từ chưa xác minh được. Có thể **đề xuất** giữ lại để xác minh trước khi chọn cấp, nhưng phải trình bày đây là nội dung bổ sung cần thống nhất.

Bài không cung cấp quy tắc phê duyệt nội dung, thực hiện chi tiền, ủy quyền hay quyền bỏ qua kiểm soát. Không đưa các cơ chế đó vào kết luận như sự thật đã có.

### 2.3. Dòng phạm vi tối thiểu

Đề xuất ghi gần kết luận:

> Đánh giá điều gì, trên tập nào, trong kỳ nào, tại thời điểm chốt nào, bằng phiên bản quy tắc nào và từ nguồn nào?

Ví dụ giả lập: “Đánh giá cấp được chọn ở lần chuyển đầu của 20 phiếu có tiền hợp lệ và chứng từ đã xác minh đủ trong một đợt thí điểm giả lập, chốt theo bản dữ liệu B02–B03.”

Tên gọi “đợt thí điểm” trong bài chỉ là bối cảnh giả lập. Các mã B02–B03 là nhãn bằng chứng nội bộ của ví dụ, không phải đường dẫn tới tệp có thật.

Nếu thiếu ngày, phiên bản hay nguồn quan trọng trong dự án thực tế, cần ghi đó là khoảng trống và xác minh. Không tự thêm thông tin để làm báo cáo trông đầy đủ.

## 3. Tách bốn lớp để tránh kết luận quá mức

| Lớp | Nội dung | Ví dụ giả lập |
|---|---|---|
| Quan sát hoặc dữ kiện | Điều được nguồn phù hợp xác nhận | Phiếu E05 có tiền 20 triệu, đủ chứng từ, lần đầu chuyển trưởng bộ phận |
| Diễn giải | Ý nghĩa khi đối chiếu với chuẩn | E05 sai cấp ở lần chuyển đầu vì từ 20 triệu phải chuyển giám đốc |
| Giả thuyết | Cách giải thích còn cần kiểm tra | Có thể dùng sai dấu so sánh hoặc dùng nhầm đầu vào/phiên bản |
| Khuyến nghị | Việc nên làm dựa trên bằng chứng và hệ quả | Kiểm tra logic, dữ kiện đã dùng và lịch sử triển khai; xác minh các ca quanh mốc |

Không cần bốn đoạn cho mọi câu. Điều quan trọng là người đọc nhận ra câu nào đã có căn cứ và câu nào vẫn đang được đề xuất.

Cụm “có thể” cũng không tự làm một giả thuyết trở thành hữu ích. Nên nói cách kiểm tra, chẳng hạn đối chiếu đầu vào thực sự dùng, phiên bản quy tắc và kết quả tại các ca dưới/đúng/trên mốc.

### 3.1. Phân biệt kết luận mô tả và kết luận nhân quả

- **Mô tả:** đã quan sát bao nhiêu sai cấp, chờ ở đâu, ai phản hồi điều gì.
- **So sánh:** các nhóm hoặc các kỳ khác nhau ở chỉ số nào, theo định nghĩa nào.
- **Nhân quả:** một thay đổi đã gây ra kết quả nào, sau khi xem xét các cách giải thích khác.
- **Dự báo hoặc kỳ vọng:** điều dự kiến xảy ra nếu thực hiện một phương án, dựa trên giả định nào.

Một số đo sau thay đổi chỉ hỗ trợ mô tả. Kể cả có trước–sau, khác biệt về lượng việc, loại phiếu, vai trò, nhân sự, độ bao phủ hoặc các thay đổi cùng kỳ vẫn có thể ảnh hưởng kết quả.

Không viết “đã tiết kiệm” khi mới có kỳ vọng tiết kiệm; không viết “do thay đổi” khi mới biết hai việc xảy ra cùng kỳ. Nếu ước tính, ghi phương pháp, giả định và phạm vi.

### 3.2. Kết luận của người phân tích khác quyết định của người có trách nhiệm

BA có thể khuyến nghị tiếp tục, sửa, thu thập thêm dữ liệu hoặc thu hẹp phạm vi. Người có trách nhiệm ra quyết định cân nhắc bằng chứng, chi phí, ràng buộc và hậu quả theo cơ chế tổ chức.

Báo cáo nên phân biệt:

- Khuyến nghị BA đưa ra.
- Quyết định thực sự đã được người có trách nhiệm ghi nhận.
- Điều kiện hoặc phạm vi quyết định.
- Việc đã được thực hiện và bằng chứng hoàn thành.

Không viết “đã thống nhất” chỉ vì một phương án xuất hiện trên slide. Ngược lại, không cần trì hoãn mọi hành động nhỏ chỉ vì chưa biết mọi nguyên nhân; hành động có thể được chọn phù hợp với quyền hạn và mức bằng chứng hiện có.

## 4. Tổ chức bằng chứng để kết luận có thể truy vết

### 4.1. Hồ sơ bằng chứng đề xuất

| Trường | Nội dung cần ghi |
|---|---|
| Định danh | Mã giúp tham chiếu nhất quán |
| Câu hỏi được hỗ trợ | Bằng chứng trả lời nhận định nào? |
| Nguồn và cách lấy | Hệ thống nguồn, quan sát, phỏng vấn hoặc tài liệu; điều kiện truy cập |
| Phạm vi | Đối tượng, kỳ, thời điểm chốt, đơn vị đếm |
| Phiên bản | Dữ kiện, quy tắc và phương pháp áp dụng |
| Kết quả | Dữ liệu hoặc nội dung đã xác nhận |
| Chất lượng | Thiếu, trễ, xung đột, mức bao phủ và cách đối soát |
| Giới hạn sử dụng | Điều bằng chứng chưa cho phép kết luận |
| Trách nhiệm | Ai cung cấp, ai giải thích được nguồn và cách tính |

Một mã nguồn đơn thuần chưa đủ nếu không biết nó đại diện điều gì. Trong dự án thực tế, người đọc được phép truy cập cần có cách xem tài liệu hoặc dữ liệu tương ứng; không đưa dữ liệu cá nhân hay giao dịch ngoài quyền truy cập vào báo cáo.

### 4.2. Ba bản sao không phải ba nguồn độc lập

Một bảng điều khiển, bản xuất dữ liệu và ảnh chụp cùng sinh từ một nguồn không phải ba bằng chứng độc lập về sự kiện nghiệp vụ. Chúng có thể giúp tái lập phép tính nhưng cùng chịu lỗi của nguồn gốc.

Khi các nguồn khác nhau, BA cần kiểm tra định nghĩa và thời điểm trước khi nói chúng “mâu thuẫn”. Một hệ thống ghi đã nhận yêu cầu trong khi hệ thống nguồn chưa ghi nhận hiệu lực có thể đang mô tả hai giai đoạn khác nhau.

Có thể kết hợp nhật ký, chứng từ nguồn, quan sát và trao đổi với người dùng. Sự hội tụ giúp củng cố nhận định nếu các nguồn phù hợp và đủ độc lập; không dùng số lượng nguồn để thay cho kiểm tra chất lượng.

### 4.3. Giữ cả bằng chứng không thuận với kết luận

Báo cáo nên ghi trường hợp phản ví dụ và giải thích chưa thống nhất. Nếu một ca tương tự được xử lý đúng, điều đó có thể giúp xác định phạm vi lỗi; không xóa ca đúng để làm vấn đề có vẻ phổ biến hơn.

Nếu chỉ chọn các phiếu có khiếu nại, kết quả không đại diện tự động cho mọi phiếu. Nếu chỉ phỏng vấn người đã hoàn thành, chưa phản ánh đầy đủ người dừng hoặc không thực hiện được.

[Hướng dẫn truyền đạt chất lượng và sự không chắc chắn của Government Analysis Function](https://analysisfunction.civilservice.gov.uk/policy-store/communicating-quality-uncertainty-and-change/) nhấn mạnh việc nêu nguồn, giới hạn và điều có thể suy ra; giới hạn quan trọng cần xuất hiện gần thông điệp chính. Đây là tham khảo phương pháp, không phải quy định nội bộ áp đặt cho tình huống.

## 5. Diễn đạt mức chắc chắn theo từng nhận định

### 5.1. Hỏi chắc chắn về điều gì

Một sự kiện riêng lẻ có thể đã được xác nhận rõ nhưng tần suất của nó trong toàn bộ tổ chức vẫn chưa biết. Có thể chắc rằng một phiếu sai cấp, đồng thời chưa biết nguyên nhân hoặc mức phổ biến.

Đề xuất đánh giá từng nhận định theo các câu hỏi:

- Nguồn có xác nhận trực tiếp điều đang nói không?
- Dữ kiện và quy tắc có đúng thời điểm, đúng phiên bản không?
- Độ bao phủ của tập cần đánh giá là bao nhiêu?
- Có trường hợp chưa rõ, nguồn xung đột hoặc cách giải thích khác không?
- Phương pháp chọn mẫu cho phép khái quát đến đâu?
- Thiết kế đánh giá có hỗ trợ kết luận nhân quả không?
- Điều gì mới xuất hiện sẽ làm thay đổi kết luận?

Không lấy mức chắc chắn về một phần để gán cho toàn bộ câu dài. Ví dụ “đã xác nhận sai cấp, chắc chắn do đào tạo và chắc chắn sẽ hết sau hướng dẫn” chứa ba nhận định khác nhau; bằng chứng của phần đầu không tự hỗ trợ hai phần sau.

### 5.2. Một cách dùng nhãn định tính

Bảng sau là **quy ước trình bày đề xuất**, không phải thang đo xác suất đã được kiểm định:

| Nhãn | Khi sử dụng trong bài | Cách diễn đạt cần kèm theo |
|---|---|---|
| Đã xác nhận trong phạm vi | Có đủ bằng chứng phù hợp để đối chiếu nhận định cụ thể | Phạm vi, nguồn và điều kiện xác nhận |
| Được hỗ trợ nhưng còn giới hạn | Có bằng chứng liên quan, còn hạn chế ảnh hưởng độ rộng kết luận | Hạn chế nào, tác động gì, cần thêm gì |
| Chưa đủ cơ sở kết luận | Thiếu dữ kiện then chốt, nguồn chưa thống nhất hoặc phương pháp chưa trả lời được câu hỏi | Phần đang thiếu và bước xác minh tiếp |

Không chuyển nhãn “đã xác nhận” thành xác suất 100% cho mọi phạm vi. Không tự đặt “tin cậy 95%” chỉ vì nhận định có nhiều nguồn hoặc được nhóm đồng ý.

Nếu tổ chức dùng các nhãn cao/vừa/thấp, BA cần mô tả nghĩa và căn cứ. Tránh để “mức thấp” bị hiểu thành “tác động nhỏ”: độ chắc chắn của bằng chứng khác mức nghiêm trọng của hậu quả.

[GovS 010 về phân tích](https://www.gov.uk/government/publications/government-analysis-functional-standard--2/government-functional-standard-govs-010-analysis) gợi ý nhận diện nguồn không chắc chắn, giải thích ảnh hưởng tới quyết định và tránh thể hiện sự tự tin không có căn cứ. Trong bài này, đó là tham khảo để thiết kế cách báo cáo, không phải cơ chế phê duyệt của tổ chức.

### 5.3. Không chắc chắn có nhiều nguồn

| Nguồn không chắc chắn | Ví dụ giả lập | Cách trình bày phù hợp |
|---|---|---|
| Thiếu dữ liệu | Hai phiếu chưa biết cấp đã chuyển | Báo số chưa rõ và ảnh hưởng tới tỷ lệ toàn tập |
| Sai hoặc trễ ghi nhận | Nhật ký nhận khác thời điểm nghiệp vụ | Nêu ý nghĩa mốc và kết quả đối soát |
| Mẫu hẹp | Chỉ xem một đợt thí điểm | Không khái quát thành tỷ lệ của mọi kỳ |
| Chọn mẫu có chủ đích | Phỏng vấn người gặp khó khăn | Mô tả phát hiện, không suy tỷ lệ toàn bộ |
| Định nghĩa thay đổi | Kỳ trước tính theo phiếu, kỳ sau theo lần thử | Không so trực tiếp hoặc cần tính lại cùng định nghĩa |
| Giả định | Chi phí xử lý lại chưa được đo | Nêu là giả định, chưa gọi là tiền đã tiết kiệm |
| Nguyên nhân chưa rõ | Sai ở ranh giới nhưng chưa biết thành phần gây sai | Giữ giả thuyết và cách kiểm tra |
| Chưa có đối chiếu tác động | Chỉ có dữ liệu sau thay đổi | Chưa khẳng định thay đổi làm giảm lỗi |

Khoảng tin cậy thống kê, nếu được tính bằng phương pháp phù hợp, không tự xử lý mọi lỗi nguồn, thiên lệch chọn mẫu hay thiếu dữ liệu. Bài này không xây dựng khoảng tin cậy thống kê; ví dụ giới hạn ở mục 6 chỉ mô tả ảnh hưởng của các kết quả chưa rõ trong một tập hữu hạn.

## 6. Ví dụ hoàn chỉnh: kết luận từ một hồ sơ bằng chứng

### 6.1. Bộ dữ liệu giả lập và nguồn tham chiếu

Một đợt đánh giá giả lập tạo các nguồn sau. Các nhóm phiếu định tuyến, ca kiểm soát và ca chờ có phạm vi riêng; không cộng chúng thành một mẫu số chung.

| Mã | Nội dung được cung cấp trong ví dụ | Giới hạn |
|---|---|---|
| B01 | Quy tắc tiền → chứng từ → cấp ở mục 2, dùng cùng phiên bản cho đợt đang xét | Chưa có quy tắc duyệt nội dung hoặc chi tiền |
| B02 | Danh sách 20 phiếu E01–E20; mỗi phiếu một phiên bản đầu vào, đều có tiền nguyên dương và chứng từ đã xác minh đủ | Chỉ đại diện cho tập 20 phiếu này |
| B03 | Xác định được cấp lần chuyển đầu của 18/20 phiếu: 17 đúng, 1 sai là E05; E19 và E20 chưa biết cấp | Chưa có kết quả của hai phiếu; không chứng minh toàn bộ thứ tự quy trình |
| B04 | Hai ca kiểm soát độc lập I01 và I02 có bằng chứng đã chuyển cấp khi chưa đủ điều kiện | Không thuộc tập E01–E20; không phải mẫu đại diện về tần suất vi phạm |
| B05 | Bốn vòng chờ độc lập W1–W4, dữ kiện ở mục 6.3 | Không đủ để kết luận phân bố chờ toàn hệ thống |
| B06 | Bốn người được chọn có chủ đích để trao đổi; hai người nói có lúc chưa rõ đã gửi thành công hay chưa | Không phải khảo sát đại diện; chưa xác định nguyên nhân gửi lại hoặc sai cấp |

Chi tiết sai lệch:

- **E05:** tiền **20.000.000 đồng**, chứng từ đủ; lần đầu chuyển trưởng bộ phận, sau đó sửa sang giám đốc. Dữ kiện tại thời điểm lần đầu đã được xác nhận.
- **I01:** tiền **0 đồng**, chứng từ đủ; vẫn được chuyển cấp.
- **I02:** tiền **15.000.000 đồng**, thiếu chứng từ; đã chuyển trưởng bộ phận rồi mới trả bổ sung.

Không có dữ liệu trước thay đổi, ngưỡng thời gian cam kết, chi phí làm lại hoặc kết quả chi tiền. Vì vậy, bộ dữ liệu chưa trả lời mức giảm lỗi do thay đổi, vi phạm cam kết thời gian hoặc giá trị tiền đã tiết kiệm.

### 6.2. Tỷ lệ quan sát, độ bao phủ và giới hạn do phần chưa rõ

Định nghĩa đề xuất cho tập E01–E20:

> Tỷ lệ sai cấp lần đầu quan sát được = số phiếu đủ điều kiện có cấp lần đầu sai / số phiếu đủ điều kiện xác định được cấp lần đầu.

Tính được:

| Thông tin | Cách tính | Kết quả |
|---|---:|---:|
| Sai cấp quan sát được | 1 / 18 | Khoảng 5,56% |
| Bao phủ xác định cấp | 18 / 20 | 90% |
| Chưa biết cấp | 2 / 20 | 10% |

Tỷ lệ 90% là **độ bao phủ**, không phải mức chắc chắn 90%, tỷ lệ tuân thủ toàn bộ hoặc điểm chất lượng.

Có thể mô tả giới hạn của tỷ lệ sai trong **chính tập 20 phiếu**, nếu 18 kết quả đã xác định và tư cách đủ điều kiện của cả 20 phiếu được giữ đúng:

- Nếu hai phiếu chưa rõ đều đúng: 1/20 = **5%** sai.
- Nếu hai phiếu chưa rõ đều sai: 3/20 = **15%** sai.
- Nếu một phiếu đúng, một phiếu sai: 2/20 = **10%** sai.

Khoảng **5%–15%** này là giới hạn theo các khả năng của hai kết quả chưa rõ. Đây **không phải khoảng tin cậy thống kê**, không gắn xác suất cho các khả năng và không áp dụng tự động cho mọi phiếu tương lai.

Cách viết đúng phạm vi:

> Trong 18 phiếu xác định được cấp lần chuyển đầu, có một phiếu sai, tương đương khoảng 5,56%; độ bao phủ là 18/20. Tỷ lệ sai chính xác của toàn bộ 20 phiếu chưa biết do hai kết quả chưa rõ.

Có thể bổ sung giới hạn 5%–15% khi nó giúp quyết định. Không cần đưa mọi phép tính vào thông điệp ngắn, nhưng phải giữ phần “hai kết quả chưa rõ” nếu bỏ nó sẽ làm người đọc hiểu sai.

I01 và I02 là vi phạm điều kiện hoặc thứ tự kiểm soát. Chúng cần xuất hiện trong kết luận, nhưng không đưa vào mẫu số của tỷ lệ sai cấp trong tập đủ điều kiện. Đề bài không cung cấp tổng số ca kiểm soát tương ứng, nên không tính được tỷ lệ phổ biến của hai loại vi phạm này.

### 6.3. Trình bày thời gian chờ có điểm kết thúc và còn mở

Định nghĩa đo đề xuất: chờ bắt đầu khi phiếu có tiền hợp lệ, chứng từ đã xác minh đủ và vào hàng đợi; kết thúc khi người có thẩm quyền bắt đầu xử lý. Đây không phải thời gian đến khi duyệt xong hoặc chi tiền.

Tập B05 dùng cùng ngày giả lập, cùng múi giờ, đo thời gian trôi qua và chốt lúc **11:00**:

| Vòng chờ | Vào hàng đợi | Bắt đầu xử lý | Tình trạng tại 11:00 |
|---|---|---|---|
| W1 | 08:00 | 08:30 | Đã bắt đầu |
| W2 | 08:10 | 09:40 | Đã bắt đầu |
| W3 | 08:10 | Chưa có | Xác nhận vẫn đang chờ |
| W4 | 08:20 | Thiếu dữ liệu | Chưa rõ tình trạng |

Báo cáo phù hợp:

- Hai vòng có chờ kết thúc quan sát được: W1 **30 phút**, W2 **90 phút**; trung bình của hai vòng này **60 phút**.
- W3 có tuổi chờ còn mở **170 phút** tại 11:00.
- W4 chưa đủ dữ liệu để xác định thời gian chờ kết thúc hoặc tình trạng còn chờ.

Không lấy 170 phút làm thời gian chờ đã kết thúc. Không gán W4 bằng 0 hoặc tự xếp đang chờ. Không gọi 60 phút là trung bình chờ của mọi phiếu.

Chưa có lịch giờ làm việc hoặc cam kết thời gian nên chưa tính vi phạm cam kết. Chỉ thời gian chờ cũng chưa chứng minh nguyên nhân; cần xem hàng đợi, bàn giao, quyền và dấu vết xử lý.

### 6.4. Lập bảng nhận định và mức chắc chắn

| Nhận định | Bằng chứng | Kết luận về mức chắc chắn trong phạm vi |
|---|---|---|
| E05 sai cấp lần đầu | B01 và B03, dữ kiện 20 triệu/đủ chứng từ đã xác nhận | Đã xác nhận đối với E05; sửa sau không xóa lỗi lần đầu |
| Có 1/18 sai trong nhóm xác định được | B02–B03 và định nghĩa chỉ số | Đã xác nhận phép đếm của tập có kết quả |
| Tỷ lệ sai của toàn hệ thống là 5,56% | Không có mẫu và phạm vi đủ rộng để hỗ trợ | Chưa đủ cơ sở |
| I01, I02 vi phạm kiểm soát | B01 và B04 | Đã xác nhận hai ca; chưa biết mức phổ biến |
| Sai cấp do đào tạo thiếu | Chưa có đối chiếu nguyên nhân | Chưa đủ cơ sở |
| Có người chưa rõ phản hồi gửi | B06 | Được hỗ trợ trong bốn cuộc trao đổi; không suy tỷ lệ người dùng chung |
| Thay đổi đã giảm lỗi hoặc tiết kiệm tiền | Chưa có dữ liệu đối chiếu tác động/chi phí | Chưa đủ cơ sở |

B06 có thể gợi ý hướng quan sát trải nghiệm nhưng chưa chứng minh E05 sai vì người dùng thiếu hiểu biết hoặc yêu cầu gửi lại vì phản hồi giao diện. Không nối các bằng chứng khác loại chỉ vì chúng cùng xuất hiện trong đợt đánh giá.

## 7. Viết thông điệp chính và trình bày theo lớp thông tin

### 7.1. Một cấu trúc ngắn có thể dùng

Mẫu đề xuất:

> **Kết luận:** [Điều quan trọng nhất đã được hỗ trợ].
>
> **Căn cứ và phạm vi:** [Số liệu/ca cụ thể, nguồn, kỳ và phiên bản].
>
> **Mức chắc chắn và giới hạn:** [Điều đã xác nhận; phần chưa rõ ảnh hưởng gì].
>
> **Hành động:** [Việc đề xuất, người phụ trách, thời điểm xem lại và bằng chứng cần có].

Không cần dùng nhãn này trên mọi báo cáo. Có thể viết thành một đoạn, miễn giữ đủ ý và tránh nhồi tất cả chi tiết nguồn vào câu mở đầu.

Ví dụ giả lập:

> Đợt đánh giá xác nhận còn sai lệch về chọn cấp và kiểm soát đầu vào. Trong 18/20 phiếu đủ điều kiện xác định được cấp lần đầu, có một phiếu sai ở mốc 20 triệu đồng; hai phiếu chưa rõ kết quả nên chưa biết tỷ lệ sai chính xác của toàn tập. Hai ca kiểm soát độc lập cho thấy có chuyển cấp khi tiền bằng 0 hoặc thiếu chứng từ. Đề xuất ưu tiên xác minh đường kiểm soát và ranh giới 20 triệu, đồng thời đối soát hai kết quả còn thiếu. Chưa có dữ liệu để kết luận mức giảm lỗi hoặc tiền đã tiết kiệm do thay đổi.

Thông điệp này nói rõ vấn đề mà không khẳng định mọi đường tiếp nhận đều lỗi. Nó cũng không để độ bao phủ 90% che mất hai vi phạm ngoài tập đủ điều kiện.

### 7.2. Các lớp thông tin phục vụ người đọc khác nhau

Đề xuất ba lớp:

1. **Thông điệp để quyết định:** phát hiện quan trọng, giới hạn có thể đổi quyết định và hành động cần chọn.
2. **Bảng phát hiện:** từng nhận định, bằng chứng, tác động đã biết, mức chắc chắn và đề xuất.
3. **Chi tiết tái lập:** định nghĩa chỉ số, cách chọn tập, nguồn, phiên bản, trường hợp chưa rõ và phép tính.

Người đọc nhanh vẫn phải thấy giới hạn then chốt ở lớp đầu. Không giấu hai kết quả chưa rõ trong phụ lục rồi để tiêu đề nói “tỷ lệ sai hệ thống là 5,56%”.

Khi trình bày bằng biểu đồ, đặt đơn vị, kỳ, mẫu số và phần chưa rõ gần hình. Không dùng màu xanh của độ bao phủ để ngụ ý toàn bộ quy trình đạt yêu cầu. Với một vài con số và trạng thái như ví dụ này, bảng nhỏ thường đủ rõ.

### 7.3. Chuẩn bị trao đổi mà không làm mất ranh giới bằng chứng

Những câu hỏi thường gặp có thể được trả lời như sau:

| Câu hỏi | Cách trả lời dựa trên ví dụ |
|---|---|
| “Vậy hệ thống đã tốt hơn chưa?” | Chưa có dữ liệu đối chiếu trước thay đổi; hiện mới mô tả sai lệch và chờ trong các tập đã nêu |
| “Chỉ một lỗi thì có cần làm gì không?” | Tần suất đã biết còn giới hạn; lỗi chạm quy tắc bắt buộc, nên có căn cứ để kiểm tra và sửa đúng phạm vi |
| “Lỗi đã sửa rồi thì bỏ khỏi báo cáo được không?” | Giữ sai lần đầu và ghi rõ đã sửa; hiệu lực sửa cần có bằng chứng riêng |
| “Có chắc do người dùng không?” | Chưa; cần kiểm tra đầu vào, logic, phiên bản, quyền và thao tác thực tế |
| “Cần bao nhiêu dữ liệu nữa?” | Xác định theo câu hỏi còn thiếu; trước mắt là kết quả E19/E20 và bằng chứng kiểm soát, không tự đặt cỡ mẫu cho mọi câu hỏi |

Nếu một ý kiến phản biện làm lộ dữ kiện mới, BA nên ghi nhận và kiểm tra lại nhận định liên quan. Sự đồng thuận trong cuộc họp không thay thế xác minh nguồn; bất đồng cũng không tự làm một ca đã có bằng chứng trở nên chưa tồn tại.

## 8. Chuyển kết luận thành hành động có thể theo dõi

### 8.1. Mỗi hành động cần gắn với một vấn đề cụ thể

Một hành động đề xuất nên có:

- Nhận định hoặc khoảng trống bằng chứng làm căn cứ.
- Mục đích: giảm sai lệch, xác minh nguyên nhân, bổ sung dữ liệu hoặc thử phương án.
- Người/nhóm chịu trách nhiệm theo cơ cấu thực tế.
- Việc cần làm và phạm vi.
- Thời điểm xem lại hoặc điều kiện kích hoạt xem lại.
- Bằng chứng hoàn thành và tiêu chí quan sát kết quả.
- Phần phụ thuộc hoặc rủi ro còn lại có liên quan trực tiếp.

“Cải thiện hệ thống” hoặc “theo dõi thêm” chưa đủ cụ thể. “Đối soát kết quả chuyển đầu của E19/E20 với nguồn, cập nhật đúng/sai/chưa rõ và tính lại chỉ số” là việc có thể kiểm tra.

Không đặt tên một người hoặc hạn cam kết như thể họ đã nhận việc nếu chưa có căn cứ. Trong bài học có thể dùng vai trò và mốc **đề xuất**, sau đó để tổ chức phân công theo cách làm thực tế.

### 8.2. Kế hoạch hành động giả lập

Quy ước giả lập: D0 là ngày báo cáo được bàn giao. Các hạn dưới đây chỉ là đề xuất cho bài tập, không phải cam kết đã được chấp nhận.

| Việc đề xuất | Căn cứ | Vai trò đề xuất phụ trách/phối hợp | Thời điểm xem lại đề xuất | Bằng chứng cần có |
|---|---|---|---|---|
| Đối soát E19/E20 | B03 còn hai kết quả chưa rõ | Chủ dữ liệu phối hợp vận hành | D0 + 2 ngày làm việc | Kết quả có nguồn hoặc lý do vẫn chưa xác định; bảng tính cập nhật |
| Rà đường kiểm soát tiền/chứng từ | I01 và I02 vi phạm | Chủ quy trình phối hợp BA và nhóm thực hiện giải pháp | D0 + 3 ngày làm việc | Đường đi thực tế, dữ kiện, phiên bản và phạm vi bị ảnh hưởng |
| Kiểm tra ranh giới 20 triệu | E05 sai cấp lần đầu | Chủ quy tắc phối hợp nhóm thực hiện giải pháp | D0 + 3 ngày làm việc | Đối chiếu đầu vào/logic; kết quả ca dưới, đúng và trên mốc |
| Chọn và thực hiện biện pháp sửa theo nguyên nhân đã xác minh | Kết quả hai việc rà trên | Vai trò sở hữu phần bị lỗi | Lập mốc sau khi biết phạm vi | Thay đổi cụ thể, kết quả kiểm tra liên quan và dấu vết triển khai |
| Theo dõi chờ với dữ liệu đầy đủ hơn | B05 có vòng mở và chưa rõ | Chủ hàng đợi phối hợp chủ dữ liệu | Kỳ đo tiếp theo được thống nhất | Mốc chờ đóng/mở, số thiếu dữ liệu và cách tính cùng định nghĩa |

Việc đã sửa một lỗi chưa đồng nghĩa đạt mọi mục tiêu đánh giá. Cần phân biệt:

- **Đã thực hiện thay đổi:** có bằng chứng thay đổi được áp dụng.
- **Đã kiểm tra hành vi mong đợi:** ca liên quan cho kết quả đúng.
- **Đã quan sát kết quả vận hành:** chỉ số thực tế sau thay đổi được ghi nhận.
- **Đã chứng minh tác động:** có thiết kế và bằng chứng đủ để quy kết kết quả cho thay đổi.

Không tự nhảy từ mức đầu sang mức cuối.

### 8.3. Ưu tiên hành động theo hệ quả và độ chắc chắn

Độ chắc chắn cao không đồng nghĩa luôn ưu tiên cao nhất. Một vấn đề đã được xác nhận nhưng tác động hẹp có thể đứng sau việc xác minh một rủi ro lớn chưa rõ.

Đề xuất cân nhắc: tính bắt buộc của quy tắc, hậu quả có thể xảy ra, phạm vi đã biết, khả năng tiếp diễn, chi phí xử lý và mức không chắc chắn có thể làm đổi quyết định.

Trong ví dụ, đã có căn cứ để kiểm tra kiểm soát tiền/chứng từ và mốc 20 triệu mà chưa cần kết luận tỷ lệ toàn hệ thống. Đồng thời, đối soát hai kết quả còn thiếu giúp quyết định dựa trên tập dữ liệu đầy đủ hơn. Hai loại hành động có thể bổ sung cho nhau.

Nếu cần biện pháp tạm thời trong dự án thực tế, phải nêu phạm vi, căn cứ quyền và cách theo dõi phù hợp với quy trình đang có. Bài không tự đặt một cơ chế ngoại lệ hay quyền bỏ qua điều kiện bắt buộc.

### 8.4. Khi nào cập nhật kết luận

Đề xuất cập nhật khi:

- E19/E20 được xác định hoặc phát hiện nguồn cũ sai.
- Có bằng chứng về nguyên nhân và phạm vi của I01, I02 hoặc E05.
- Định nghĩa chỉ số hay quy tắc áp dụng thay đổi.
- Xuất hiện kết quả vận hành sau biện pháp sửa.
- Một giả định quan trọng không còn đúng.

Mỗi bản cập nhật nên giữ mốc chốt, thay đổi và lý do. Nếu E19/E20 được xác nhận, báo cáo phiên bản mới có thể tính tỷ lệ toàn tập 20; không sửa bản cũ thành như lúc đó đã biết.

Một hành động có thể được đóng khi có bằng chứng đáp ứng tiêu chí đã nêu. Nếu chưa đạt, ghi nội dung còn lại và mốc xử lý tiếp theo; tránh đóng chỉ vì đã trao đổi hoặc đã gửi yêu cầu cho bên khác.

## 9. Viết kết luận trong các tình huống độc lập

Các ca dưới đây độc lập với hồ sơ B01–B06 và với nhau. Không cộng số giao dịch, phiếu, CRM, hồ sơ nhà cung cấp hoặc sự kiện thành một tập chung.

### 9.1. Hoàn tiền: phân biệt kết quả kỳ vọng và hiệu lực đã xác nhận

Dữ kiện giả lập: đơn hàng **900.000 đồng**, hai ý định hoàn **300.000 đồng** và **200.000 đồng**, yêu cầu thứ hai gửi trùng.

Kết quả kỳ vọng khi hai ý định có hiệu lực đúng một lần:

- Tổng hoàn **500.000 đồng**.
- Phần giá trị đơn hàng còn lại **400.000 đồng**.
- Bản gửi trùng không tạo ý định hoàn mới.

Cách trình bày phụ thuộc bằng chứng:

| Bằng chứng đang có | Kết luận phù hợp |
|---|---|
| Chỉ biết dữ kiện bài và lượt gửi | Kết quả kỳ vọng là 500.000/400.000; chưa biết hiệu lực thực tế |
| Nguồn giao dịch xác nhận hai hiệu lực đúng một lần | Có thể kết luận đã hoàn 500.000 đồng trong phạm vi nguồn đã xác nhận |
| Biết đã nhận bản trùng nhưng chưa rõ hiệu lực | Có gửi trùng; chưa kết luận có hoặc không có hoàn trùng |
| Phát hiện thêm hiệu lực do bản trùng | Báo sai lệch thực tế và số tiền nguồn xác nhận; không xóa sự kiện để làm mất dấu |

Đề xuất đối soát theo mã đơn, định danh ý định/yêu cầu và giao dịch nguồn. Cùng số tiền không đủ để nhận biết cùng ý định. Lượt nhận không phải số lần hoàn có hiệu lực; phản hồi tiếp nhận không tự chứng minh tiền đã được hoàn.

Khi kết quả chưa rõ, khuyến nghị nên là xác minh theo cơ chế liên kết và chống lặp đã thống nhất, không tự coi thất bại để tạo một ý định mới không liên quan. Đây chỉ là tình huống học tập, không thực hiện giao dịch thật.

### 9.2. Fit-Gap: kết luận giữa hai phương án CRM

Bài Fit-Gap so sánh đúng **CRM-A và CRM-B**. Đề xuất trình bày theo cùng yêu cầu, phiên bản tiêu chí và bằng chứng.

Ví dụ cách viết khi thiếu dữ kiện:

> Hai phương án chưa có đủ bằng chứng so sánh cho các yêu cầu còn mở. Chưa đủ cơ sở chọn phương án thắng. Đề xuất xác minh khoảng trống trên cùng tác vụ và cập nhật tác động, chi phí, ràng buộc cần thiết trước khi xếp ưu tiên.

Không viết “CRM-A tốt hơn” nếu chỉ có một màn trình diễn thuận lợi. Nếu dùng bản mẫu, ghi rõ giới hạn; không biến khả năng của bản mẫu thành năng lực đã chứng minh của sản phẩm vận hành.

Khi đã có kết luận lựa chọn trong dự án thực tế, cần lưu căn cứ, trọng số nếu có, giả định và phần chưa rõ tại thời điểm đó. Khi đánh giá sau triển khai, đối chiếu kết quả với giả định ban đầu mà không viết lại điều lúc chọn chưa biết.

### 9.3. Nhà cung cấp: loại hồ sơ chưa chứng minh đủ trước điểm số

Ba hồ sơ nhà cung cấp độc lập với bài CRM, ký hiệu **NCC1, NCC2, NCC3**. Giả lập bổ sung: NCC1 và NCC3 chứng minh đáp ứng điều kiện bắt buộc; NCC2 chưa chứng minh đủ.

Kết luận phù hợp:

> Trong lần đánh giá giả lập này, NCC1 và NCC3 được vào vòng chấm điểm; NCC2 bị loại vì chưa chứng minh đủ điều kiện bắt buộc. Chưa có điểm và trọng số để xếp hạng hai hồ sơ còn lại.

Không gọi NCC2 là bên có năng lực kém nhất chỉ từ việc chưa chứng minh đủ. Kết luận được hỗ trợ là tình trạng điều kiện trong lần đang xét. Tuy vậy, giá thấp hoặc điểm trình diễn không bù được điều kiện bắt buộc để đưa NCC2 vào chấm.

Nếu quy trình cho phép bổ sung và đánh giá lại, lưu bằng chứng mới, thời điểm và kết luận mới cùng lịch sử trước. Không ghi đè thành như hồ sơ đã đủ từ đầu. Bài chưa cho nội dung điều kiện cụ thể, nên không tự thêm loại giấy phép/chứng chỉ hoặc tiêu chuẩn thực tế.

### 9.4. API giao hàng: nhận đủ chưa có nghĩa xử lý đúng

Giả lập bổ sung: nguồn xác nhận vận đơn **WB001** có trình tự nghiệp vụ **E1 → E2 → E3**. Hệ thống nhận **E1, E3, E3, E2**.

Có thể kết luận:

- **4 lượt nhận**, **3 định danh duy nhất** theo khóa **(mã vận đơn, mã sự kiện)**.
- E3 được gửi trùng; E2 đến muộn so với E3.
- Sau lượt cuối, tập đã nhận có đủ E1–E3 theo tập kỳ vọng nguồn xác nhận.

Chưa thể từ đó kết luận trạng thái đích đúng, không có áp dụng trùng hoặc không có lỗi tích hợp. Cần kiểm tra dấu vết áp dụng và hiệu lực. Theo trình tự nguồn đã xác nhận và khi không có quy tắc khác cho phép, E2 đến muộn không được làm tiến độ lùi sau E3.

Không suy thứ tự nghiệp vụ từ tên mã hoặc thứ tự mạng. Hai thông điệp cùng khóa khác nội dung là xung đột cần xác minh, không mặc nhiên là bản sao hợp lệ.

Với khả năng thất lạc, cần tập kỳ vọng và mốc/thời hạn đối soát đã thống nhất. Chưa thấy sự kiện tại một thời điểm chưa đủ để gọi mất. Thông điệp đã đến nhưng thiếu mã sự kiện là vấn đề dữ liệu/truy vết khác với sự kiện không đến.

Khuyến nghị cụ thể có thể là đối soát WB001 theo khóa ghép, kiểm tra thứ tự và hiệu lực áp dụng, ghi riêng trùng/muộn/chưa rõ. Không tự đặt trạng thái, chính sách thông báo hoặc cam kết thời gian chưa được cung cấp.

## 10. Tự kiểm tra cách diễn đạt trước khi trình bày

Đây là danh sách để người học vận dụng khi viết báo cáo, không thay thế việc kiểm chứng chuyên môn của một dự án:

- Câu mở đầu có trả lời đúng câu hỏi đánh giá không?
- Mỗi nhận định quan trọng có nguồn và phạm vi tương ứng không?
- Số đếm dùng đơn vị gì; tử số và mẫu số có cùng định nghĩa không?
- Dữ kiện, quy tắc và kết luận có đúng phiên bản/thời điểm không?
- Đã phân biệt kỳ vọng, đã nhận, đã có hiệu lực và đã đạt giá trị chưa?
- Phần chưa rõ hoặc đang chờ có còn hiện rõ gần thông điệp chính không?
- Có gọi độ bao phủ là độ chắc chắn hoặc khoảng giới hạn thiếu dữ liệu là khoảng tin cậy không?
- Có biến giả thuyết, ý kiến hoặc sự đồng thuận thành sự thật không?
- Hành động có phạm vi, người phụ trách được đề xuất và bằng chứng kiểm chứng không?
- Có câu nào khẳng định nguyên nhân, tiết kiệm hoặc cải thiện vượt quá thiết kế đánh giá không?

Một chỉnh sửa ngắn thường tạo khác biệt lớn:

| Câu quá mức | Câu phù hợp hơn với dữ liệu bài |
|---|---|
| “Hệ thống sai 5,56% với độ chắc chắn 90%.” | “Có 1/18 phiếu sai trong nhóm xác định được; độ bao phủ 18/20.” |
| “Chờ trung bình một giờ, không có vấn đề lớn.” | “Hai vòng đã kết thúc có trung bình 60 phút; một vòng còn chờ 170 phút và một vòng chưa rõ.” |
| “Lỗi do đào tạo.” | “Chưa xác định nguyên nhân; cần đối chiếu dữ kiện, logic và đường thao tác.” |
| “Đã hoàn 500.000 đồng vì yêu cầu được nhận.” | “500.000 đồng là tổng kỳ vọng; hiệu lực cần xác nhận ở nguồn giao dịch.” |
| “Đề xuất tiếp tục theo dõi.” | “Đề xuất chủ dữ liệu đối soát E19/E20 và cập nhật kết luận tại mốc đã thống nhất.” |

## 11. Bài tập thực hành

Các bài chỉ dùng dữ liệu giả lập đã cung cấp. Hãy tự làm trước khi xem mục 12.

### Bài 1. Tách lớp nhận định

Phân loại từng câu là quan sát, diễn giải, giả thuyết, khuyến nghị hoặc nhận định chưa đủ bằng chứng. Viết lại nếu cần:

a. “E05 có tiền 20 triệu, đủ chứng từ, lần đầu chuyển trưởng bộ phận.”

b. “E05 sai cấp theo quy tắc từ 20 triệu chọn giám đốc.”

c. “Lỗi chắc chắn do người dùng chưa học kỹ.”

d. “Nên kiểm tra đầu vào thực sự dùng và phiên bản logic.”

e. “Sửa lỗi này sẽ làm giảm 50% thời gian chờ.”

f. “Hai người trong bốn cuộc trao đổi nói có lúc chưa rõ đã gửi thành công, nên đa số nhân sự gặp vấn đề.”

### Bài 2. Tính và viết kết luận định tuyến

Dùng B01–B04:

1. Tính tỷ lệ sai cấp quan sát và độ bao phủ.
2. Nêu giới hạn thấp/cao của tỷ lệ sai trong đúng tập 20 phiếu nếu hai kết quả còn thiếu lần lượt đều đúng hoặc đều sai.
3. Giải thích vì sao giới hạn đó không phải khoảng tin cậy thống kê.
4. Viết một kết luận tối đa một đoạn, giữ E19/E20, lỗi E05 đã sửa và hai ca I01/I02 trong đúng phạm vi.
5. Liệt kê hai điều chưa thể kết luận từ bộ dữ liệu.

### Bài 3. Trình bày chờ và mức chắc chắn

Dùng B05:

1. Tính chờ W1, W2 và trung bình của hai vòng đã kết thúc.
2. Tính tuổi chờ W3 tại 11:00; trình bày W4 thế nào?
3. Viết lại câu: “Mọi phiếu đều chờ trung bình 60 phút, có một phiếu vi phạm cam kết.”
4. Cần thêm dữ kiện nào để đánh giá cam kết và nguyên nhân chờ?

### Bài 4. Lập nhận định và kế hoạch hành động

Chọn E05 và khoảng trống E19/E20:

1. Viết nhận định cùng nguồn và mức chắc chắn theo quy ước đề xuất.
2. Nêu điều gì có thể làm bạn thay đổi kết luận.
3. Với mỗi mục, đề xuất một hành động, vai trò phụ trách, mốc xem lại và bằng chứng hoàn thành.
4. Phân biệt hoàn tất thay đổi, quan sát kết quả sau thay đổi và chứng minh tác động.

### Bài 5. Viết kết luận đúng cho các ca độc lập

1. Với đơn 900.000 đồng, hai ý định hoàn 300.000 và 200.000 đồng, lần thứ hai gửi trùng: hãy viết riêng kết quả kỳ vọng và điều kiện để khẳng định đã hoàn thực tế.
2. Với CRM-A và CRM-B chưa có đủ bằng chứng/chi phí/tiêu chí cần thiết: viết kết luận và hành động tiếp theo, không tự chọn bên thắng.
3. Với ba hồ sơ nhà cung cấp theo mục 9: viết ai được chấm điểm, ai bị loại và điều chưa thể xếp hạng.
4. Với WB001 nhận E1, E3, E3, E2: viết điều đã biết, điều chưa biết và một bước đối soát.
5. Nếu một sự kiện chưa thấy, nêu điều kiện cần trước khi kết luận thất lạc.

### Bài 6. Soạn phần trình bày cho người quyết định

Viết một bản trình bày ngắn gồm:

- Thông điệp chính trả lời việc đánh giá cấp chuyển và kiểm soát đầu vào.
- Tối đa ba bằng chứng quan trọng.
- Hai giới hạn có thể ảnh hưởng cách sử dụng kết quả.
- Hai hành động đề xuất có trách nhiệm và tiêu chí kiểm chứng.

Không dùng nhãn “ổn”, “tốt hơn” hoặc “chắc chắn” nếu chưa nêu chuẩn và căn cứ. Không tự thêm dữ liệu trước thay đổi, chi phí, năng lực sản phẩm hoặc cam kết thời gian.

## 12. Gợi ý đáp án tự đối chiếu

### Bài 1

a. Quan sát/dữ kiện được B03 xác nhận trong phạm vi E05.

b. Diễn giải từ B01 và B03; đã xác nhận E05 sai cấp lần đầu.

c. Chưa đủ bằng chứng về nguyên nhân. Có thể viết: “Chưa xác định nguyên nhân; cần kiểm tra cách hiểu quy tắc, dữ kiện thực dùng, logic và phiên bản liên quan.” Không mặc định đào tạo là nguyên nhân.

d. Khuyến nghị xác minh, phù hợp với khoảng trống nguyên nhân.

e. Dự báo tác động chưa có căn cứ trong bài. Chưa có phương pháp hoặc dữ liệu để định lượng giảm 50%; có thể đề xuất đo chờ sau thay đổi mà chưa hứa mức giảm.

f. Nửa đầu mô tả B06; phần suy ra đa số không hợp lệ. Viết: “Hai trong bốn người được chọn có chủ đích nêu trải nghiệm chưa rõ phản hồi gửi; phát hiện gợi ý quan sát thêm, chưa ước lượng được tỷ lệ toàn bộ nhân sự.”

### Bài 2

1. Sai quan sát: 1/18 ≈ **5,56%**. Bao phủ: 18/20 = **90%**.
2. Hai phiếu chưa rõ đều đúng: 1/20 = **5%**; đều sai: 3/20 = **15%**. Một sai, một đúng cho 2/20 = **10%**.
3. Đây là các khả năng của hai kết quả thiếu trong tập hữu hạn đã nêu, không phải khoảng suy luận từ lấy mẫu với mức xác suất. Không gắn nhãn tin cậy 90% hoặc 95%.
4. Một đáp án có thể viết:

> Trong 18/20 phiếu đủ điều kiện xác định được cấp đầu tiên, có một phiếu sai, khoảng 5,56%; hai phiếu E19/E20 chưa rõ nên tỷ lệ sai toàn tập chưa xác định chính xác. E05 đúng 20 triệu đồng đã được sửa sang giám đốc nhưng vẫn sai ở lần chuyển đầu. Hai ca I01/I02 độc lập cho thấy vi phạm kiểm soát tiền hoặc chứng từ, cần báo cáo riêng ngoài mẫu số sai cấp của tập đủ điều kiện.

5. Chưa thể kết luận tỷ lệ sai toàn hệ thống, mức tuân thủ toàn bộ, nguyên nhân, tác động giảm lỗi hoặc tiền đã tiết kiệm. Chọn hai trong các nội dung này và nêu phần bằng chứng thiếu.

### Bài 3

1. W1 **30 phút**, W2 **90 phút**; trung bình của hai vòng kết thúc quan sát được **60 phút**.
2. W3 **170 phút tuổi chờ còn mở** tại 11:00. W4 chưa rõ, không gán 0 hoặc tự coi còn chờ.
3. Có thể viết: “Hai vòng có điểm kết thúc có trung bình chờ 60 phút. Một vòng được xác nhận vẫn chờ, tuổi 170 phút tại 11:00; một vòng chưa rõ tình trạng. Chưa có căn cứ đánh giá vi phạm cam kết.”
4. Cần ngưỡng/cam kết thực sự áp dụng, lịch làm việc nếu đo giờ làm việc, định nghĩa mốc và dữ liệu đủ. Để tìm nguyên nhân, cần lịch sử bàn giao/hàng đợi, quyền, dấu vết xử lý và nguồn liên quan; chỉ thời lượng chưa đủ.

### Bài 4

- **E05:** “Đã xác nhận sai cấp lần đầu trong phạm vi E05”, căn cứ B01/B03. Nếu phát hiện dữ kiện hoặc quy tắc áp dụng tại thời điểm đó khác điều đã cung cấp, phải xem lại kết luận; việc sửa sau đó không tự xóa lỗi lần đầu.
- **E19/E20:** “Chưa đủ cơ sở kết luận cấp đúng/sai”, căn cứ khoảng trống B03. Bằng chứng nguồn xác định cấp sẽ cho phép cập nhật và tính lại tập 20.

Hành động đề xuất:

- Chủ quy tắc phối hợp nhóm thực hiện giải pháp đối chiếu đầu vào, phiên bản và logic quanh 20 triệu; mốc xem lại có thể dùng D0 + 3 ngày làm việc như giả lập. Bằng chứng gồm nguyên nhân đã xác minh và kết quả các ca dưới/đúng/trên mốc khi đủ điều kiện.
- Chủ dữ liệu phối hợp vận hành đối soát E19/E20; mốc đề xuất D0 + 2 ngày làm việc. Bằng chứng là nguồn xác định được kết quả hoặc lý do vẫn chưa xác định, cùng bảng chỉ số và kết luận cập nhật.

Hoàn tất sửa nghĩa là thay đổi có bằng chứng đã áp dụng. Quan sát kết quả nghĩa là dữ liệu sau sửa được đo cùng định nghĩa. Chứng minh tác động cần thiết kế/bằng chứng để quy kết thay đổi gây ra kết quả, vượt quá việc chỉ thấy chỉ số sau đó tốt hơn.

### Bài 5

1. Kỳ vọng: tổng hoàn **500.000 đồng**, còn **400.000 đồng** của giá trị đơn, khi hai ý định có hiệu lực đúng một lần. Chỉ khẳng định đã hoàn khi nguồn giao dịch xác nhận; lượt gửi hoặc bản trùng chưa cho biết hiệu lực. Đối soát định danh ý định/yêu cầu, không dùng số tiền làm khóa đủ.
2. Chưa đủ cơ sở chọn CRM thắng. Đề xuất xác minh cùng yêu cầu, phiên bản tiêu chí, bằng chứng đáp ứng, khoảng trống và dữ kiện chi phí/ràng buộc cần thiết. Không suy năng lực thật từ bản mẫu.
3. Theo giả lập, NCC1 và NCC3 được chấm; NCC2 bị loại vì chưa chứng minh đủ điều kiện bắt buộc. Giá không bù được điều kiện. Chưa có trọng số/điểm nên chưa xếp hạng NCC1 và NCC3.
4. Biết **4 lượt nhận**, **3 định danh duy nhất**, E3 trùng, E2 đến muộn; sau lượt cuối không thiếu E1–E3 trong tập đã nhận nguồn xác nhận. Chưa biết việc áp dụng/trạng thái/hiệu lực đúng chưa. Đề xuất đối soát theo vận đơn và mã sự kiện, kiểm tra dấu vết áp dụng và quy tắc nguồn.
5. Cần tập kỳ vọng, khóa đối soát và mốc/thời hạn đã thống nhất cùng kết quả xác minh. Chưa thấy tại một thời điểm chưa tự chứng minh mất; cùng khóa khác nội dung cần xác minh xung đột.

### Bài 6

Một cách trình bày phù hợp:

> Đánh giá giả lập xác nhận còn sai lệch chọn cấp và kiểm soát đầu vào. Trong 18/20 phiếu đủ điều kiện có kết quả cấp lần đầu, có một phiếu sai ở mốc 20 triệu đồng; độ bao phủ là 90%. Hai ca độc lập cho thấy tiền bằng 0 hoặc thiếu chứng từ vẫn được chuyển cấp. Hai kết quả định tuyến chưa rõ và chưa có dữ liệu trước thay đổi, nên chưa xác định tỷ lệ sai toàn tập hoặc tác động cải thiện.
>
> Đề xuất chủ dữ liệu đối soát E19/E20, hoàn tất bằng kết quả có nguồn hoặc giải thích phần vẫn chưa rõ và tính lại chỉ số. Đề xuất chủ quy trình/chủ quy tắc phối hợp nhóm thực hiện giải pháp xác minh kiểm soát tiền, chứng từ và ranh giới 20 triệu; kiểm chứng bằng dấu vết đường xử lý cùng các ca tiền không hợp lệ, thiếu chứng từ, dưới/đúng/trên mốc khi đủ điều kiện.

Đáp án khác có thể phù hợp nếu giữ đúng quy tắc, phạm vi, bằng chứng và giới hạn; các vai trò/hạn mới cần được ghi là đề xuất. Không yêu cầu mọi câu kết luận dài, nhưng giới hạn có thể làm đổi quyết định phải hiện rõ.
