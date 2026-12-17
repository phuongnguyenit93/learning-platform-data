# Ghi nhận bất định, giới hạn bằng chứng và ý kiến khác biệt

Một bảng so sánh có thể trông đầy đủ vì mọi ô đều có điểm, dù nhiều điểm chỉ dựa trên lời giới thiệu hoặc một ca trình diễn. Một cuộc họp có thể kết thúc với một khuyến nghị, dù vẫn còn người lo rằng phương án không bao phủ kênh tích hợp. Nếu những điều đó không được ghi lại, người đọc sau dễ hiểu khuyến nghị là kết luận chắc chắn và đã có sự thống nhất rộng hơn thực tế.

Trong Business Analysis, việc ghi nhận bất định không chỉ là thêm một dòng cảnh báo cuối báo cáo. BA cần làm rõ phát biểu nào dựa trên bằng chứng gì, bằng chứng giới hạn ở đâu, điều gì chưa biết và ý kiến khác nhau có thể ảnh hưởng đến quyết định như thế nào. Hồ sơ phải giúp người có trách nhiệm biết cần kiểm chứng thêm, có thể tiếp tục bước nào và điều kiện nào còn đang mở.

Bài học dùng tình huống duyệt phiếu giả lập làm ví dụ chính. Các phát biểu, ý kiến, mã hồ sơ và dữ liệu thực hành đều là nội dung học tập, không phải lời nói của cá nhân hay kết quả của một hệ thống thật. Chưa có SLA, mục tiêu định lượng, danh sách chứng từ hoặc quyền hạn mới được cung cấp; không tự bổ sung để lấp chỗ trống.

## 1. Giữ rõ điều đã biết trước khi bàn về điều chưa biết

Các quy tắc đã xác nhận là:

| Mã | Quy tắc |
|---|---|
| R1 | Trước tiên kiểm tra số tiền phải là số nguyên dương |
| R2 | Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt |
| R3 | Phiếu hợp lệ, đủ chứng từ, dưới 20.000.000 đồng do trưởng bộ phận duyệt |
| R4 | Phiếu hợp lệ, đủ chứng từ, từ 20.000.000 đồng do giám đốc duyệt |

Cần đo thời gian chờ và tỷ lệ sai cấp. Chưa có mức cải thiện hay SLA để tự dùng làm ngưỡng đánh giá.

Không gọi mọi nội dung là “còn ý kiến”. Với tiền hợp lệ, đủ chứng từ, đúng 20 triệu, cấp đúng đã rõ là giám đốc. Nếu một bản triển khai giao trưởng bộ phận, đó là sai lệch so với R4; không phải hai cách hiểu ngang nhau cần lấy trung bình.

Ngược lại, “nguồn chứng từ chưa xác minh được” không đồng nghĩa “đã xác nhận thiếu”. Chưa có đủ quy tắc cho trạng thái này thì cần làm rõ hợp đồng xử lý. Không tự chọn một nhánh để bộ tiêu chí trông hoàn chỉnh.

### Phân loại phát biểu

| Loại | Ví dụ giả lập | Cách ghi |
|---|---|---|
| Quy tắc đã xác nhận | Từ 20 triệu, đủ điều kiện, giám đốc duyệt | Ghi nguồn quy tắc trong dự án và nghĩa vụ tương ứng |
| Quan sát | Bản thử trả cấp trưởng bộ phận ở ca 20 triệu | Gắn dữ liệu, phiên bản và bằng chứng |
| Suy luận | Có thể dấu so sánh ở ngưỡng đang sai | Nêu là giả thuyết, cần kiểm tra nguyên nhân |
| Giả định | Mọi kênh đều đi qua bước kiểm tra chung | Nêu cách kiểm chứng và hệ quả nếu sai |
| Đề xuất | Thử tích hợp thêm trước khi quyết định | Nêu câu hỏi, đầu ra và điều kiện cần trả lời |
| Ưu tiên hoặc ý kiến | Muốn giảm thao tác của người gửi sau khi đạt quy tắc | Gắn người/nhóm quan tâm, lý do và cách đánh đổi |
| Quyết định | Tiếp tục thử giới hạn theo phạm vi đã xác nhận | Ghi người/vai trò có quyền, điều kiện và việc còn mở |

Một suy luận hợp lý vẫn không trở thành quan sát. Thấy ca ngưỡng sai chưa chứng minh nguyên nhân nằm ở mô hình; dữ liệu đơn vị, ánh xạ hoặc phiên bản cũng có thể liên quan.

## 2. Các dạng bất định cần ghi khác nhau

“Chưa chắc” là một nhãn quá rộng. Có thể phân biệt:

| Dạng | Ví dụ | Cách làm rõ |
|---|---|---|
| Thiếu dữ liệu | Chưa biết người nhận đã bắt đầu hay chưa | Đối soát nguồn và trạng thái; không tự gán giá trị |
| Bằng chứng chưa bao phủ | Mới thử màn hình, chưa thử API | Mở rộng kiểm tra đúng kênh còn thiếu |
| Bằng chứng mâu thuẫn | Phản hồi chọn giám đốc nhưng công việc giao trưởng bộ phận | Xác định hai nguồn đang phản ánh bước nào, đối soát theo định danh |
| Chưa rõ quy tắc | Chưa quy định xử lý khi nguồn chứng từ chưa xác minh | Chuyển câu hỏi cho người có trách nhiệm làm rõ |
| Giả định về khả năng | Tin rằng nền tảng có thể xuất đủ lịch sử | Thử xuất, đọc và dựng lại câu hỏi nghiệp vụ |
| Ước lượng tương lai | Công sức tích hợp phụ thuộc một điểm chưa khảo sát | Ghi điều kiện và khoảng ước lượng có căn cứ nếu có |
| Biến động trong vận hành | Khoảng chờ khác nhau giữa các lượt | Mô tả tập dữ liệu, phân bố và bối cảnh; không chỉ tìm thêm một giá trị |
| Khác biệt về ưu tiên | Nhóm gửi muốn ít thao tác, nhóm xử lý muốn kiểm tra kỹ hơn | Làm rõ mục tiêu, tác động và thẩm quyền đánh đổi |

Không phải mọi bất định được giải bằng thêm dữ liệu. Bất đồng về ưu tiên cần một quyết định có trách nhiệm. Quy tắc thiếu cần được làm rõ bởi bên có quyền xác nhận. Dữ liệu nhiều hơn không tự giải quyết hai vấn đề này.

Ngược lại, không đưa dữ kiện có thể đối soát ra biểu quyết. Việc một công việc có được tạo trước khi trả lại hay không phải dựa trên bằng chứng, không dựa trên số người đồng ý.

## 3. Một bằng chứng hỗ trợ được phát biểu nào?

Mỗi bằng chứng cần có phạm vi. “Đã xem trình diễn” chưa cho biết câu hỏi nào được kiểm tra.

Có thể ghi một bản ghi bằng chứng như sau:

```text
Mã bằng chứng:
Phát biểu hoặc nghĩa vụ đang được kiểm tra:
Dữ liệu và tiền điều kiện:
Nguồn, phiên bản, cấu hình và môi trường:
Thời điểm và người/vai trò ghi nhận:
Quan sát gốc:
Cách diễn giải hoặc ánh xạ:
Điều bằng chứng hỗ trợ:
Điều chưa được chứng minh:
Vấn đề hoặc mâu thuẫn:
Liên kết với ca, phương án và quyết định:
```

Trong tài liệu dự án, chỉ định người và nguồn thực tế theo quyền truy cập phù hợp. Không bịa tên người xác nhận cho đầy mẫu.

### Ví dụ về giới hạn bằng chứng

| Quan sát | Điều có thể nói | Điều chưa đủ căn cứ nói |
|---|---|---|
| Trả đúng giám đốc ở 25 triệu, đủ chứng từ | Ca đó có đầu ra phù hợp trong bản thử | Đúng ở ngưỡng 20 triệu hoặc mọi đầu vào |
| Phản hồi cuối là cần bổ sung | Phản hồi cuối của ca thiếu chứng từ phù hợp về mã | Chưa từng chọn cấp trước đó |
| Có tệp mô hình xuất được | Có thể lấy tệp ở phạm vi đã thử | Đích thực thi cùng nghĩa hoặc đủ dữ liệu tích hợp |
| Báo cáo có cấp hiện tại | Có một trường phản ánh cấp hiện tại | Truy được cấp giao lần đầu sau sửa |
| Có hai khoảng chờ hoàn tất | Tính được số liệu của hai khoảng đó | Đại diện toàn bộ phiếu đang mở hoặc phiếu thiếu dữ liệu |
| Nhà cung cấp nói có thể cấu hình | Có một tuyên bố hoặc đề xuất | Tính năng đã hoạt động và được kiểm chứng |

Giới hạn không phủ nhận giá trị của bằng chứng. Nó giữ cho phát biểu vừa đủ với điều đã quan sát.

### Giữ quan sát gốc cùng kết quả chuẩn hóa

Nếu các sản phẩm dùng mã khác nhau, cần bảng ánh xạ để so sánh. Giữ kết quả gốc và cách chuyển đổi, tránh chỉ giữ nhãn “đạt” rồi không truy lại được.

Nếu một phản hồi được giải thích là “chưa chọn cấp”, cần kiểm tra nó có nghĩa đó trong hợp đồng thực tế và công việc đã phát sinh hay chưa. Một trường cấp rỗng không tự chứng minh thứ tự tuân thủ R2.

## 4. Dùng sổ bất định để nối điểm chưa biết với quyết định

Một danh sách câu hỏi chưa trả lời sẽ ít hữu ích nếu không biết chúng chặn quyết định nào. Có thể dùng cấu trúc:

| Trường | Nội dung cần ghi |
|---|---|
| Mã | Liên kết với phương án, tiêu chí và bằng chứng |
| Phát biểu chưa chắc | Điều gì chưa biết hoặc đang có cách hiểu khác nhau |
| Dạng bất định | Dữ liệu, quy tắc, phạm vi, ước lượng, ưu tiên hoặc dạng khác |
| Căn cứ hiện có | Điều đã biết, nguồn và giới hạn |
| Hệ quả | Nếu không đúng hoặc không làm rõ thì quyết định bị ảnh hưởng ra sao |
| Bước làm rõ | Đối soát, thử, khảo sát, xác nhận quy tắc hoặc quyết định ưu tiên |
| Trách nhiệm cần chốt | Vai trò có thể cung cấp bằng chứng hoặc ra quyết định |
| Thời điểm cần biết | Trước bước phụ thuộc nào; không nhất thiết là một ngày tùy ý |
| Trạng thái | Mở, đang xác minh, đã làm rõ hoặc không còn áp dụng có lý do |
| Kết quả và ảnh hưởng | Phương án, điểm, phạm vi hoặc khuyến nghị cần cập nhật gì |

Không coi một câu trả lời mới là đã đóng bất định nếu chưa trả lời đúng câu hỏi. Ví dụ, hỏi về thứ tự xử lý nhưng chỉ nhận thêm một ảnh phản hồi cuối thì nghĩa vụ R2 vẫn chưa được chứng minh.

### Ưu tiên điều cần làm rõ

Có thể xem ba yếu tố:

1. Điều chưa biết có thể thay đổi lựa chọn hay tính phù hợp không?
2. Hệ quả nếu suy đoán sai là gì?
3. Có cách thu bằng chứng với công sức hợp lý trước bước cam kết không?

Một khoảng trống về khả năng kiểm tra tiền trước chọn cấp có thể chặn việc coi phương án đáp ứng R1. Nó cần được ưu tiên hơn một khác biệt về bố cục báo cáo khi còn chưa rõ điều kiện bắt buộc.

Không cần gán xác suất giả cho mọi câu hỏi. Nếu chưa có căn cứ ước lượng, ghi chưa đủ thông tin và xác định cách kiểm chứng. Một điểm tự tin cá nhân không biến thành xác suất kỹ thuật hoặc nghiệp vụ.

### Phân biệt giảm bất định và giảm vấn đề thực tế

Thử lại để biết nguyên nhân chọn sai cấp giúp giảm điều chưa biết. Nó chưa sửa công việc sai đã tạo. Ngược lại, chuyển một công việc sang đúng cấp có thể xử lý tác động của phiếu đó nhưng chưa giải thích nguyên nhân hoặc phạm vi các phiếu khác.

Theo dõi cả hai phần để tránh đóng một hồ sơ chỉ vì một trong hai đã được xử lý.

## 5. Ghi mức độ chắc mà không giả vờ chính xác

Nên mô tả độ chắc theo bằng chứng thực tế:

| Cách ghi | Ý nghĩa |
|---|---|
| Tuyên bố chưa được kiểm chứng | Có nguồn phát biểu, chưa có quan sát đủ để xác nhận |
| Có bằng chứng giới hạn | Đã quan sát ở ca, kênh hoặc môi trường cụ thể |
| Có bằng chứng phù hợp trong phạm vi đã xác định | Nghĩa vụ của phạm vi đó đã được đối chiếu theo kế hoạch |
| Có bằng chứng trái với phát biểu | Đã quan sát sai lệch cụ thể |
| Có nguồn mâu thuẫn chưa giải quyết | Chưa thể kết luận chung, cần làm rõ quan hệ giữa các nguồn |

Các nhãn không thay thế nội dung bằng chứng. “Độ chắc cao” vẫn phải gắn với phát biểu và phạm vi cụ thể. Không nói độ chắc cao cho cả sản phẩm chỉ từ vài ca.

Nếu dùng một thang số, phải giải thích nó là gì và được tạo thế nào. Không gán “90% chắc” nếu chỉ có cảm nhận từ một buổi trình diễn. Tỷ lệ ca thử phù hợp cũng không tự là xác suất đúng ở toàn bộ đầu vào vận hành.

### Ước lượng bằng khoảng khi có căn cứ

Có thể mô tả công sức bằng các kịch bản có điều kiện:

- Khi dùng được giao diện hiện có, công việc gồm những phần nào.
- Khi phải viết thêm bộ chuyển đổi, cần bổ sung những phần nào.
- Khi chưa biết khả năng xuất dữ liệu, khoản chuyển đổi nào còn chưa thể ước lượng.

Không cần tự điền số thấp/cao để có một khoảng. Nếu có số, nêu nguồn, phạm vi, những khoản chưa tính và điều kiện khiến kết quả đổi. Không chọn điểm giữa như thể đó là giá trị chắc chắn.

Với chỉ số vận hành, trình bày số quan sát và dữ liệu chưa rõ có thể có ích hơn một điểm tổng duy nhất. Một trung bình từ ba khoảng chờ không nên được ghi như kết quả chắc chắn của toàn bộ quy trình.

## 6. Giữ ý kiến khác biệt theo đúng loại bất đồng

Có những ý kiến có thể cùng hợp lý nhưng ưu tiên khác nhau; có những phát biểu bị bằng chứng bác bỏ. Ghi nhận đầy đủ không có nghĩa coi chúng có cùng trọng lượng.

| Dạng bất đồng | Ví dụ giả lập | Cách xử lý |
|---|---|---|
| Về dữ kiện | Không thống nhất công việc đã tạo hay chưa | Đối soát định danh, thời điểm và nguồn |
| Về ý nghĩa quy tắc | Có người cho 20 triệu thuộc trưởng bộ phận | Đối chiếu R4 đã xác nhận; không thay bằng biểu quyết |
| Về phạm vi | Có người chỉ xét màn hình, người khác xét cả API | Chốt phạm vi quyết định và đánh giá lại tương ứng |
| Về mức bằng chứng | Một bên chấp nhận phản hồi cuối, bên khác yêu cầu thứ tự | Nối với nghĩa vụ R2 và cách chứng minh đã chốt |
| Về ưu tiên | Hai phương án cùng đáp ứng, nhưng muốn ít thao tác hay dễ duy trì hơn | Trình bày đánh đổi, nguồn ưu tiên và thẩm quyền quyết định |
| Về mức rủi ro còn lại | Khác nhau về việc nên thử thêm trước cam kết | Ghi kịch bản, bằng chứng, hệ quả và người có quyền xem xét |

Không viết “nhóm kỹ thuật phản đối” khi ý kiến thực tế chỉ là “chưa có bằng chứng cho API”. Cách ghi đó biến một giới hạn có thể kiểm tra thành mâu thuẫn con người.

Cũng không rút gọn ý kiến thành “đồng ý” nếu người đó chỉ đồng ý tiếp tục thử, còn chưa đồng ý triển khai.

### Mẫu ghi ý kiến khác biệt

```text
Nội dung đang được xem xét:
Ý kiến hoặc khuyến nghị chính:
Ý kiến khác biệt:
Người/vai trò nêu ý kiến trong dự án:
Lý do, mục tiêu hoặc bằng chứng của mỗi ý kiến:
Điểm các bên thống nhất:
Điểm còn khác:
Đây là bất đồng về dữ kiện, quy tắc, phạm vi hay ưu tiên?
Bước làm rõ hoặc cơ chế quyết định:
Kết quả, lý do và điều kiện:
Ý kiến còn được giữ sau quyết định:
Thời điểm/điều kiện xem xét lại:
```

Cần ghi trung tính và đúng ý. Nếu tóm tắt lời người khác, đánh dấu là tóm tắt; nếu dùng trích dẫn trong dự án thực tế, giữ đúng nội dung và nguồn. Các câu thoại trong bài là giả lập, không phải trích dẫn cá nhân thật.

### Khi chưa giải quyết hết

Một quyết định có thể được đưa ra trong phạm vi thẩm quyền với một số ý kiến còn được giữ. Hồ sơ phải nêu người quyết định, lý do, giới hạn và điều kiện tiếp theo.

Không dùng sự im lặng như bằng chứng mọi người đã đồng ý. Không ghi một cam kết của vai trò chưa thực sự xác nhận. Nếu chưa có người có quyền quyết định hoặc điều kiện bắt buộc chưa được chứng minh, cần giữ trạng thái còn chờ thay vì tự đóng.

Một ý kiến lo ngại có căn cứ không bị xóa chỉ vì phương án khác có điểm tổng cao. Nó cần được giải thích đã xử lý, còn tồn tại hay cần làm rõ như thế nào.

## 7. Không lấp khoảng trống bằng điểm số

Một bảng điểm có thể làm mất ý nghĩa của bất định nếu mọi ô trống được biến thành 0 hoặc điểm trung bình.

Phải tách ít nhất:

- Không phù hợp đã được chứng minh.
- Chưa chứng minh được.
- Không áp dụng có lý do.
- Chưa thực hiện đánh giá.
- Có bằng chứng phù hợp trong phạm vi.

Một điểm thấp biểu diễn mức đáp ứng kém theo thang đã định nghĩa. “Chưa biết” biểu diễn thiếu căn cứ để đặt điểm. Hai trạng thái không thay thế nhau.

### Điều kiện bắt buộc cần được xử lý trước

Với bài lựa chọn nhà cung cấp, bên chưa chứng minh đủ điều kiện phải bị loại khỏi tập chấm điểm hiện tại. Không cho 0 ở điều kiện thiếu rồi để giá hoặc giao diện bù lại.

Ví dụ giả lập gồm **ba hồ sơ độc lập NCC-A, NCC-B, NCC-C**, không phải hai phương án CRM của bài Fit-Gap:

| Hồ sơ | Bằng chứng về cổng R1–R4, tác động và dữ liệu đo | Xử lý trước chấm |
|---|---|---|
| NCC-A | Có bằng chứng phù hợp trong phạm vi mô phỏng đã xác định | Có thể vào bước đánh giá tương ứng; giữ giới hạn thử |
| NCC-B | Phản hồi cuối phù hợp nhưng chưa chứng minh thứ tự ở phiếu thiếu chứng từ | Loại khỏi tập chấm hiện tại do chưa đủ điều kiện |
| NCC-C | Có bằng chứng phù hợp trong phạm vi mô phỏng đã xác định | Có thể vào bước đánh giá tương ứng; giữ giới hạn thử |

Bảng là tình huống học tập, không phải kết quả của nhà cung cấp thật. Không thêm tiêu chuẩn pháp lý, tài chính hoặc hồ sơ chứng chỉ chưa được cung cấp.

Không kết luận NCC-B đã chắc chắn vi phạm R2 khi thiếu bằng chứng thứ tự. Nhưng cũng không coi nó đáp ứng. Hồ sơ phải ghi đúng cả hai ý: chưa chứng minh và chưa đủ điều kiện vào tập chấm.

Nếu có cơ chế bổ sung, bên đó có thể được đánh giá lại cổng. Điều kiện và cách xử lý bổ sung phải nhất quán với các hồ sơ có tình huống tương đương.

### Với tiêu chí có thể đánh đổi còn thiếu dữ liệu

Có thể hoãn kết luận xếp hạng hoặc phân tích các kịch bản có điều kiện, tùy cách đánh giá đã thống nhất. Không tự cho điểm tối đa vì tin nhà cung cấp, cũng không chọn một điểm giữa để làm bảng đầy đủ.

Nếu kiểm tra độ nhạy, nêu rõ đó là giả định: lựa chọn có đổi khi một tiêu chí chưa biết nằm ở các mức nào? Phân tích này giúp ưu tiên thu bằng chứng, không tạo ra bằng chứng thực tế cho mức đó.

Tổng điểm không thay thế một giới hạn quan trọng. Khi các phương án gần nhau nhưng khác biệt nằm trong phần dữ liệu còn thiếu, báo rằng thứ tự chưa chắc chắn và chỉ ra cách làm rõ.

## 8. Viết khuyến nghị giữ được điều kiện và giới hạn

Một cấu trúc ngắn có thể là:

```text
Điều đã có căn cứ:
Giới hạn của căn cứ:
Điều còn chưa biết hoặc đang có ý kiến khác:
Ảnh hưởng đến quyết định:
Bước được khuyến nghị và phạm vi:
Điều kiện cần giải quyết trước bước tiếp:
Trách nhiệm cần xác nhận:
Điều kiện xem xét lại:
```

Ví dụ giả lập:

> Bộ mô phỏng hỗ trợ việc tiếp tục thử tích hợp của phương án A với R1–R4, nhưng chưa có bằng chứng ở kênh API và chưa dựng lại được nguồn mốc bắt đầu. Nhóm vận hành muốn làm rõ hai điểm này trước khi đề nghị áp dụng; nhóm triển khai đề nghị thực hiện thử giới hạn để thu bằng chứng. Hai đề nghị có thể được kết hợp bằng một kế hoạch thử có câu hỏi và phạm vi rõ, nhưng chưa đủ căn cứ kết luận sẵn sàng vận hành.

Cách viết này giữ được phần thống nhất và khác biệt, đồng thời không gán cho việc thử thêm ý nghĩa phê duyệt triển khai.

Một kết luận quá mức là “đã xác nhận giải pháp đáp ứng toàn bộ” khi mới có kết quả mô phỏng. Một kết luận quá mơ hồ là “có vài rủi ro cần chú ý” nhưng không chỉ ra điều gì có thể thay đổi quyết định.

### Cập nhật khi bằng chứng thay đổi

Khi có dữ liệu mới, cần ghi điều gì được bổ sung, phát biểu nào thay đổi và kết luận cũ áp dụng cho phạm vi nào. Không xóa lịch sử chỉ vì kết quả mới thuận lợi hơn.

Nếu phát hiện bằng chứng cũ dùng sai đơn vị hoặc cấu hình, đánh dấu giới hạn mới và xác định những điểm, tỷ lệ hoặc khuyến nghị cần cập nhật. Không chỉ thay tệp đầu ra mà giữ nguyên báo cáo cũ như thể không có ảnh hưởng.

## 9. Hai ví dụ độc lập về điều chưa thể kết luận

### 9.1. Hoàn tiền: số lần nhận không bằng số lần thực hiện

Dữ kiện độc lập: đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng.

Nếu hai yêu cầu được thực hiện thành công đúng một lần mỗi yêu cầu:

```text
Tổng hoàn = 300000 + 200000 = 500000 đồng.
Giá trị còn lại = 900000 - 500000 = 400000 đồng.
```

Không tính bản gửi lại là một yêu cầu hoàn mới để ra 700.000 đồng. Nhưng chỉ có ba bản ghi nhận thông điệp cũng chưa đủ chứng minh đã thực hiện ba khoản hoàn.

Cần phân biệt bằng chứng nhận yêu cầu, phản hồi và bút toán thực tế. Nếu trạng thái thực hiện chưa rõ, ghi câu hỏi cần đối soát theo khóa nghiệp vụ và nguồn tác động.

Không dùng riêng số tiền làm khóa nhận diện trùng. Hai yêu cầu độc lập có thể cùng số tiền. Khóa, phạm vi và cách xử lý cùng khóa khác nội dung cần hợp đồng thực tế xác nhận; không tự điền.

Một ý kiến “không có lỗi vì phản hồi báo đã nhận trước đó” cần giới hạn: phản hồi đó chưa chứng minh không có bút toán lặp. Một ý kiến “chắc chắn đã hoàn thừa vì có ba bản nhận” cũng vượt bằng chứng.

### 9.2. API giao hàng: thiếu bản ghi khác chưa có hoạt động

Dữ kiện độc lập: sự kiện có thể sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo mã vận đơn và mã sự kiện.

Nếu một sự kiện chưa xuất hiện trong nguồn đang xem, các khả năng có thể khác nhau: hoạt động chưa xảy ra, sự kiện đến muộn, thất lạc hoặc nguồn quan sát thiếu. Không tự chọn một cách giải thích khi chưa có căn cứ.

Phải đối soát theo cặp mã vận đơn + mã sự kiện và hợp đồng nguồn/thứ tự. Không coi bản nhận sau cùng là sự kiện nghiệp vụ mới nhất.

Một ý kiến đề nghị “lấy trạng thái nhận cuối cho đơn giản” là đề xuất cần kiểm tra với quy tắc, không phải dữ kiện đã xác nhận. Một ý kiến lo “có thể mất sự kiện” cần chỉ rõ nguồn và cách kiểm chứng, không ghi như mất sự kiện đã được chứng minh.

Chưa có hợp đồng trạng thái, thời hạn chờ hoặc chính sách giao hàng thì ghi điểm chưa rõ. Không tự dùng một khoảng thời gian để kết luận vi phạm.

Hai ví dụ độc lập này không được cộng vào tập chỉ số sai cấp của quy trình duyệt phiếu.

## 10. Thực hành: sửa một kết luận đang che dữ liệu thiếu

### 10.1. Dữ liệu quan sát giả lập

Tất cả thời điểm cùng ngày 15/12/2026, múi giờ `+07:00`; mốc chốt là 10:00. Các phiếu độc lập. Bảng là dữ liệu học tập, chưa phải kết quả chạy một mô hình hoặc sản phẩm cụ thể.

| Phiếu | Số tiền, đồng | Chứng từ | Hành vi quan sát | Giao lần đầu | Người nhận lần đầu bắt đầu |
|---|---:|---|---|---|---|
| U01 | 19.000.000 | Đủ | Giao trưởng bộ phận | 09:00 | 09:06 |
| U02 | 20.000.000 | Đủ | Giao trưởng bộ phận lần đầu; sau đó sửa sang giám đốc | 09:05 | 09:23 |
| U03 | 25.000.000 | Đủ | Giao giám đốc | 09:10 | 09:40 |
| U04 | 18.000.000 | Đủ | Giao trưởng bộ phận; xác nhận chưa bắt đầu tại 10:00 | 09:20 | Chưa bắt đầu |
| U05 | 19.000.000 | Đủ | Giao trưởng bộ phận; nguồn bắt đầu chưa xác minh | 09:30 | Chưa biết |
| U06 | 25.000.000 | Thiếu | Phản hồi cuối cần bổ sung; chưa có bằng chứng về bước chọn cấp hoặc công việc trước đó | — | — |
| U07 | 0 | Thiếu | Dấu vết cho thấy kiểm tra chứng từ trước, trả lại ngay; chưa chọn cấp | — | — |
| U08 | 20.000.000,5 | Đủ | Chọn giám đốc và tạo công việc | — | — |

Bằng chứng và giới hạn:

- Số tiền và trạng thái chứng từ đã được xác minh như bảng.
- Cấp thực tế giao lần đầu của U01–U05 đã xác minh. Dấu vết kiểm tra tiền, chứng từ trước chọn cấp của năm phiếu này cũng đã được xác minh.
- U05 có đủ bằng chứng cấp đầu dù nguồn bắt đầu chưa rõ.
- U06 chưa có bằng chứng đủ để kết luận có hay không có chọn cấp/công việc trước trả lại. Không có quan sát vi phạm được xác nhận ở bước này.
- U07 có dấu vết sai thứ tự được xác nhận, không phải chỉ thiếu nhật ký.
- U08 đã thực sự tạo công việc; đây không chỉ là một mã hiển thị tạm.
- Chưa có mốc người nhận đúng cấp bắt đầu sau khi sửa U02, chưa có phê duyệt cuối hoặc SLA.
- Không có dữ liệu trước thay đổi để kết luận mức cải thiện.
- Dấu gạch không phải thời gian chờ bằng 0.

### 10.2. Định nghĩa chỉ số cho bài tập

```text
Tỷ lệ sai cấp lần đầu:
  Mẫu số là phiếu có số tiền nguyên dương, đủ chứng từ,
  cấp thực tế giao lần đầu đã được xác minh.
  Tử số là phiếu trong mẫu số có cấp đầu khác R3/R4.

Khoảng chờ hoàn tất của lần giao đầu:
  lúc người nhận lần đầu bắt đầu - lúc giao lần đầu.

Phiếu xác nhận chưa bắt đầu:
  báo tuổi chờ đang mở tại mốc chốt riêng.

Phiếu chưa xác minh được bắt đầu:
  báo nhóm chưa rõ, không tự gán giá trị.
```

Nếu không có mẫu số đủ điều kiện thì không báo 0% như bằng chứng không có lỗi.

### 10.3. Các phát biểu giả lập trong cuộc họp

Đây là các ý kiến được tạo cho bài tập, không phải trích dẫn người thật:

| Mã | Phát biểu |
|---|---|
| P01 | U02 đã sửa đúng cấp nên báo cáo chất lượng lần đầu hiện không còn lỗi |
| P02 | U06 trả kết quả cần bổ sung nên đã chứng minh tuân thủ đầy đủ R2 |
| P03 | U06 không có dấu vết, vậy chắc chắn đã chọn giám đốc trước rồi mới trả lại |
| P04 | U05 chưa có thời điểm bắt đầu, hãy tính chờ 0 để báo cáo đủ số |
| P05 | Nếu chỉ xét các khoảng chờ hoàn tất có bằng chứng, có thể tính một trung bình riêng và công bố nhóm chưa rõ |
| P06 | Muốn làm rõ nguồn bắt đầu của U05 trước khi kết luận khả năng đo hoàn chỉnh |
| P07 | Có thể tiếp tục một phép thử giới hạn để thu bằng chứng về U06; chưa đồng ý kết luận sẵn sàng vận hành |
| P08 | Vì trung bình chờ có vẻ thấp, có thể nói thay đổi đã làm toàn bộ quy trình nhanh hơn |

### 10.4. Nhiệm vụ

1. Phân loại phát biểu nào bị bằng chứng/quy tắc bác bỏ, phát biểu nào vượt bằng chứng và phát biểu nào là đề xuất có điều kiện.
2. Ghi sổ bất định cho U05 và U06, chỉ ra hai câu hỏi khác nhau.
3. Xác định sai lệch đã được xác nhận, không gộp chúng với phần chưa biết.
4. Tính chỉ số theo định nghĩa, nêu giới hạn của kết quả.
5. Viết lại biên bản để giữ ý kiến P06, P07 đúng phạm vi.
6. Viết một khuyến nghị ngắn cho bước tiếp theo.

### 10.5. Tự đối chiếu: mức độ được hỗ trợ của phát biểu

| Mã | Kết luận | Lý do |
|---|---|---|
| P01 | Sai với định nghĩa đã chốt | Chỉ số lần đầu giữ lỗi U02 dù đã sửa |
| P02 | Vượt bằng chứng | Phản hồi cuối chưa chứng minh thứ tự và tác động |
| P03 | Vượt bằng chứng theo hướng ngược lại | Thiếu dấu vết không tự chứng minh đã có vi phạm |
| P04 | Sai cách xử lý dữ liệu thiếu | Chưa xác minh không đồng nghĩa chờ 0 |
| P05 | Phù hợp trong phạm vi được mô tả | Giữ đúng tập hoàn tất và công bố giới hạn |
| P06 | Yêu cầu xác minh có căn cứ | U05 chặn kết luận dữ liệu đo đã hoàn chỉnh |
| P07 | Đề xuất tiếp tục kiểm chứng có điều kiện | Không phải đồng ý triển khai hoặc xác nhận R2 đã đạt |
| P08 | Vượt bằng chứng | Không có đường cơ sở; còn hồ sơ mở và dữ liệu chưa rõ |

Không cần biểu quyết P01 hoặc P04. Chúng mâu thuẫn với định nghĩa chỉ số đã chốt. P06 và P07 có thể cùng tồn tại: một bên nêu điều kiện cần làm rõ, một bên đề nghị hoạt động thu bằng chứng.

Một biên bản sai sẽ ghi “các bên đồng ý phương án đáp ứng”. Biên bản phù hợp hơn là:

> Các ý kiến nêu nhu cầu làm rõ nguồn bắt đầu U05 và bằng chứng thứ tự/tác động của U06. Có đề xuất thực hiện phép thử giới hạn để thu bằng chứng; phát biểu này chưa xác nhận sẵn sàng vận hành. Trách nhiệm, phạm vi và cơ chế quyết định bước tiếp còn cần được xác nhận theo thẩm quyền dự án.

Không tự ghi đã có một quyết định tập thể nếu đề chỉ cung cấp các phát biểu.

### 10.6. Tự đối chiếu: sổ bất định và sai lệch

| Mục | Điều đã biết | Điều chưa biết | Bước tiếp |
|---|---|---|---|
| U05 | Tiền, chứng từ và cấp đầu phù hợp; mốc giao đã biết | Người nhận đã bắt đầu chưa và nếu có thì lúc nào | Đối soát nguồn bắt đầu, giữ nhóm chưa rõ trong báo cáo |
| U06 | Tiền hợp lệ, thiếu chứng từ; phản hồi cuối cần bổ sung | Đã từng chọn cấp hoặc tạo công việc trước trả lại chưa | Thu dấu vết hoặc bằng chứng tương đương, đối soát công việc theo định danh |

Không đổi U05 thành lỗi cấp chỉ vì dữ liệu bắt đầu thiếu. Không đổi U06 thành đạt hoặc lỗi thứ tự khi chưa có căn cứ.

Những sai lệch đã xác nhận:

- U02: sai cấp lần đầu tại đúng 20 triệu.
- U07: kiểm tra chứng từ trước, trong khi số tiền 0 phải được xử lý trước theo R1.
- U08: số tiền có phần lẻ không hợp lệ nhưng đã chọn cấp và tạo công việc.

Ba sai lệch này khác nhau về nghĩa vụ. Không gọi cả ba là ba phiếu sai cấp trong mẫu số chỉ gồm phiếu hợp lệ và đủ chứng từ.

### 10.7. Tự đối chiếu: chỉ số và giới hạn

Mẫu số sai cấp lần đầu gồm U01–U05: 5 phiếu đủ điều kiện, có cấp đầu đã xác minh. U02 là một phiếu sai cấp.

```text
Tỷ lệ sai cấp lần đầu = 1 / 5 × 100% = 20%.
```

U06 thiếu chứng từ, U07 tiền bằng 0, U08 tiền không nguyên nên không thuộc mẫu số này. Cần báo riêng vi phạm điều kiện/thứ tự đã xác nhận và nghĩa vụ chưa đủ bằng chứng; không bỏ qua chúng vì nằm ngoài chỉ số.

Ba khoảng chờ đã hoàn tất:

```text
U01: 09:06 - 09:00 = 6 phút.
U02: 09:23 - 09:05 = 18 phút.
U03: 09:40 - 09:10 = 30 phút.

Trung bình = (6 + 18 + 30) / 3
           = 18 phút.
```

U04 có tuổi chờ đang mở được xác nhận là 40 phút tại 10:00, báo riêng.

U05 chưa xác minh được bắt đầu. Không gán 0 và không khẳng định đang mở 30 phút. Việc thiếu mốc bắt đầu không làm U05 mất khỏi mẫu số sai cấp vì cấp đầu của nó đã xác minh.

Khoảng 18 phút của U02 là chờ ở người nhận lần đầu. Chưa tính được thời gian đến khi người có đúng thẩm quyền bắt đầu sau sửa, phê duyệt cuối hoặc SLA.

Không có đường cơ sở để nói giảm chờ. Trung bình của ba khoảng đã hoàn tất cũng không đại diện mặc nhiên cho mọi phiếu. Không tính thời gian chờ thành công sức lao động tiết kiệm.

### 10.8. Tự đối chiếu: khuyến nghị giữ giới hạn

Một cách trình bày phù hợp:

> Trong dữ liệu giả lập, có ba sai lệch được xác nhận ở U02, U07, U08; U06 còn thiếu bằng chứng để kết luận tuân thủ thứ tự. Tỷ lệ sai cấp lần đầu trên năm phiếu đủ điều kiện là 20%. Ba khoảng chờ hoàn tất có trung bình 18 phút; U04 đang mở 40 phút, còn nguồn bắt đầu U05 chưa rõ. Cần khắc phục và kiểm chứng các sai lệch đã biết, đồng thời đối soát U05 và thu bằng chứng U06. Đề xuất thử giới hạn chỉ là bước thu bằng chứng, chưa xác nhận sẵn sàng vận hành hoặc lợi ích đã đạt.

Nếu khuyến nghị đưa vào hồ sơ thực tế, phải gắn trách nhiệm và bước quyết định theo cơ chế được tổ chức xác nhận. Bài không tự chỉ định ai có quyền phê duyệt.

## 11. Đưa sự chưa chắc vào hồ sơ quyết định

Một hồ sơ có thể giữ bảng ngắn:

| Kết luận hoặc đề xuất | Căn cứ | Giới hạn | Điều chưa rõ | Ảnh hưởng đến bước tiếp |
|---|---|---|---|---|
| Điều đã xác nhận | Mã bằng chứng/quy tắc | Phạm vi và phiên bản | Khoảng trống còn lại | Có thể tiếp tục đến đâu |
| Lựa chọn được đề nghị | Chuỗi lập luận | Giả định quyết định | Bằng chứng có thể đổi lựa chọn | Điều kiện trước cam kết |
| Ý kiến khác biệt | Lý do và mục tiêu | Phần thống nhất | Phần còn khác | Cơ chế xử lý hoặc người có quyền quyết định |

Khi đóng một mục, ghi kết quả và lý do. Khi vẫn mở, ghi điều đang chờ và hệ quả; không để một dòng “cần xác minh thêm” tồn tại mà không biết nó chặn bước nào.

Nếu quyết định sau cùng khác với một ý kiến được nêu, giữ ý kiến và lý do lựa chọn, cùng điều kiện xem xét lại nếu có. Không chỉnh biên bản thành một sự đồng thuận chưa từng xảy ra.

Một báo cáo đáng tin không cần làm mọi điều trở nên chắc chắn. Nó phải giúp người đọc phân biệt điều đã biết, điều chưa được chứng minh và lựa chọn cần có trách nhiệm; nhờ đó các bước tiếp theo dựa trên đúng phạm vi bằng chứng.
