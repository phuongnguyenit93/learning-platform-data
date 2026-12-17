# Quản lý bất đồng và dẫn dắt tới quyết định có căn cứ

Trong công việc Business Analysis (BA), bất đồng thường xuất hiện khi nhiều bên cùng nhìn một thay đổi nhưng chịu các tác động khác nhau. Vận hành muốn xử lý nhanh, kiểm soát muốn hạn chế sai sót, đội kỹ thuật muốn phạm vi khả thi, còn người tài trợ cần thấy giá trị. Một cuộc họp kết thúc trong im lặng chưa chắc đã tạo ra quyết định rõ ràng.

Bài học này thuộc chủ đề **Giao tiếp và điều phối**. Trọng tâm là cách BA biến các ý kiến đối lập thành một quyết định có chủ sở hữu, có căn cứ và có thể kiểm tra sau khi thực hiện. Tình huống xuyên suốt là cải tiến quy trình duyệt phiếu chi với dữ liệu giả lập.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt bất đồng về dữ kiện, cách hiểu, lợi ích, giải pháp và quyền quyết định.
- Điều phối thảo luận mà không đánh đồng ý kiến của người có chức vụ cao với bằng chứng.
- Tách điều kiện bắt buộc khỏi tiêu chí có thể đánh đổi.
- Ghi lại quyết định, ý kiến chưa đồng thuận và điều kiện xem xét lại.
- Chuyển kết luận thành yêu cầu, mô hình và tiêu chí nghiệm thu nhất quán.
- Xác định chỉ số để biết quyết định có tạo ra giá trị hay chỉ chuyển vấn đề sang bộ phận khác.

BA chịu trách nhiệm làm rõ vấn đề và chất lượng thông tin phục vụ quyết định. BA không mặc nhiên có quyền đổi chính sách, chấp nhận rủi ro thay tổ chức hoặc quyết định thay người được giao thẩm quyền.

## 2. Chẩn đoán đúng loại bất đồng

Hai người có thể dùng cùng một từ nhưng tranh luận về hai câu hỏi khác nhau. Trước khi tìm phương án, cần biết điều gì đang thực sự chưa thống nhất.

| Loại bất đồng | Dấu hiệu | Cách BA xử lý |
|---|---|---|
| Dữ kiện | “Phần lớn phiếu đều bị gửi sai cấp” nhưng không có thống kê | Xác định tập dữ liệu, thời kỳ, cách tính và nguồn kiểm chứng |
| Thuật ngữ hoặc phạm vi | Một bên hiểu “hợp lệ” là có số tiền, bên kia hiểu là đủ cả chứng từ | Viết định nghĩa và đưa ca cụ thể để hai bên phân loại |
| Quy tắc | Một bên muốn cho phiếu thiếu chứng từ đi duyệt | Đối chiếu quy tắc hiện hành và người có quyền phê duyệt thay đổi |
| Mục tiêu hoặc lợi ích | Giảm thời gian xử lý nhưng không muốn tăng tải kiểm tra | Làm rõ kết quả cần đạt, tác động lên từng bên và giới hạn chấp nhận |
| Phương án thực hiện | Dùng danh sách kiểm tra hay tự động hóa luồng xử lý | So sánh các phương án đáp ứng cùng yêu cầu và cùng điều kiện |
| Thẩm quyền | Mỗi bộ phận cho rằng bên khác phải quyết định | Chốt người quyết định, người cần tham vấn và thời hạn trước khi chọn giải pháp |

Một bất đồng có thể thuộc nhiều loại. Ví dụ, câu “cứ chuyển giám đốc cho an toàn” vừa là đề xuất giải pháp, vừa có thể cho thấy người nói chưa thống nhất cách hiểu về cấp duyệt.

### Tách lập trường khỏi nhu cầu

- **Lập trường:** “Tất cả phiếu phải qua giám đốc.”
- **Nhu cầu có thể nằm phía sau:** “Tôi cần tránh rủi ro duyệt sai cấp.”
- **Câu hỏi điều phối:** “Những trường hợp nào khiến anh/chị lo ngại? Nếu kiểm tra đầu vào và phân cấp được kiểm soát, nhu cầu đó còn chưa được đáp ứng ở điểm nào?”

Không tự gán động cơ. BA nêu giả thuyết rồi kiểm tra với người liên quan. Khi hiểu nhu cầu, nhóm có thể tìm được phương án khác mà không phải chấp nhận nguyên vẹn lập trường ban đầu.

## 3. Chuẩn bị một câu hỏi quyết định đủ hẹp

“Mọi người thống nhất quy trình đi” là yêu cầu quá rộng. Một câu hỏi quyết định hữu ích cần chỉ rõ đối tượng, phạm vi, giới hạn và thời điểm.

Ví dụ:

> Trong phạm vi quy tắc duyệt hiện hành, chọn cách kiểm soát đầu vào và chuyển cấp cho đợt thử nghiệm nội bộ, đồng thời thống nhất cách đo thời gian chờ và sai cấp.

Câu hỏi này **không** bao gồm quyền thay ngưỡng tiền, bỏ chứng từ hoặc cho phép ngoại lệ khẩn cấp.

Trước buổi làm việc, BA chuẩn bị một bản tóm tắt ngắn:

| Nội dung | Cần làm rõ |
|---|---|
| Vấn đề | Quan sát nào đang gây tổn thất, cho ai? |
| Quyết định cần có | Nhóm đang chọn chính sách, giải pháp hay kế hoạch kiểm chứng? |
| Phạm vi | Đơn vị, loại phiếu, hệ thống và giai đoạn nào được xét? |
| Điều kiện bắt buộc | Quy tắc nào chưa được phép thay đổi? |
| Các phương án | Bao gồm cả giữ nguyên hiện trạng nếu đó là lựa chọn thực tế |
| Căn cứ | Dữ liệu, phản hồi, kết quả thử nghiệm; phần nào còn là giả định |
| Thẩm quyền | Ai quyết định nội dung nào và ai chấp nhận rủi ro còn lại? |
| Kết quả buổi họp | Quyết định cuối cùng, quyết định có điều kiện hay một phép kiểm chứng? |

Thông báo trước cách ra quyết định. Có thể tham vấn cả nhóm nhưng để một người được giao quyền chốt. Không dùng biểu quyết để vượt qua một điều kiện bắt buộc. Cũng không để “cần đồng thuận” biến thành quyền phủ quyết không giới hạn cho mọi người.

## 4. Tạo mặt bằng căn cứ chung

Bằng chứng giúp giảm tranh luận vòng tròn, nhưng một con số có vẻ chính xác vẫn có thể được đo sai.

### 4.1. Tách bốn lớp thông tin

| Lớp thông tin | Ví dụ | Cách sử dụng |
|---|---|---|
| Quan sát | Trong mẫu, phiếu P02 được gửi giám đốc dù số tiền dưới ngưỡng | Có thể kiểm tra trên bản ghi |
| Diễn giải | Người xử lý chưa hiểu quy tắc phân cấp | Là giả thuyết cần kiểm tra, chưa phải nguyên nhân đã xác nhận |
| Dự báo | Tự động hóa sẽ giảm thời gian chờ | Cần thử nghiệm hoặc căn cứ tương đương |
| Ưu tiên | Vận hành muốn triển khai sớm hơn là có đầy đủ báo cáo | Là lựa chọn đánh đổi, không phải dữ kiện về hiệu quả |

Có thể ghi mỗi phát biểu vào sổ căn cứ với các trường: mã, nội dung, nguồn, phạm vi, thời điểm, độ tin cậy, giới hạn và câu hỏi còn mở. Một giả định phải có người kiểm chứng và hạn kiểm chứng; không nên chuyển thành “sự thật” chỉ vì được lặp lại nhiều lần.

### 4.2. Kiểm tra trước khi so sánh

Với một chỉ số, hỏi ít nhất:

1. Tử số, mẫu số và đơn vị là gì?
2. Mốc bắt đầu và kết thúc được ghi ở đâu?
3. Có loại trừ trường hợp nào không? Vì sao?
4. Các phương án có được đo trên cùng loại hồ sơ và điều kiện tương đương không?
5. Dữ liệu thiếu, xử lý lại hoặc chuyển nhầm có làm sai kết quả không?
6. Người khác có tính lại được từ dữ liệu nguồn không?

Đặc biệt, đừng so thời gian của một bên chỉ xử lý phiếu đủ điều kiện với thời gian của bên khác phải xử lý cả phiếu lỗi. Khác biệt đó có thể phản ánh cơ cấu đầu vào, không phải chất lượng giải pháp.

## 5. Điều phối cuộc trao đổi theo một trình tự rõ ràng

Có thể tổ chức một phiên làm việc 45 phút như sau. Thời lượng là gợi ý thực hành, không phải quy tắc cứng.

### Bước 1: Chốt câu hỏi và giới hạn

Dành khoảng 5 phút nhắc lại quyết định cần có, người chốt và các điều kiện chưa được phép thay đổi. Hỏi rõ có ai cho rằng phạm vi đang thiếu bên chịu tác động hay không.

Câu dẫn:

> “Hôm nay ta chọn cách thực hiện quy tắc hiện hành. Nếu cần thay quy tắc, tôi sẽ ghi thành một yêu cầu thay đổi riêng.”

### Bước 2: Cho từng bên trình bày nhu cầu

Dành khoảng 7 phút để mỗi bên nêu:

- Kết quả họ cần.
- Điều họ lo nếu phương án khác được chọn.
- Dữ liệu hoặc ví dụ hỗ trợ.
- Điều có thể linh hoạt và điều cần người có thẩm quyền chấp thuận.

Cho mọi người viết ngắn trước khi lần lượt chia sẻ giúp ý kiến của người ít nói không bị mất trong cuộc trao đổi. BA có thể diễn đạt lại rồi hỏi xác nhận, thay vì suy đoán.

### Bước 3: Xác nhận điểm đã thống nhất và điểm còn tranh luận

Dành khoảng 8 phút đưa các ý kiến lên cùng một bảng. Đánh dấu rõ: đã xác nhận, giả định, chưa rõ hoặc ngoài phạm vi.

Ví dụ:

- Đã xác nhận: số tiền phải là số nguyên dương.
- Chưa rõ: nguyên nhân chính của việc chuyển sai cấp.
- Giả định: tự động chuyển cấp sẽ làm giảm thời gian chờ.
- Ngoài phạm vi: thay ngưỡng duyệt hiện hành.

Không mở lại mọi điểm đã chốt mỗi khi một bất đồng mới xuất hiện. Nếu có căn cứ mới, ghi rõ điểm nào cần xem xét lại và vì sao.

### Bước 4: Tạo và sàng lọc phương án

Dành khoảng 10 phút để tìm các cách đáp ứng nhu cầu. Kiểm tra điều kiện bắt buộc trước, sau đó mới so sánh chi phí, thời gian, khả năng vận hành và lợi ích kỳ vọng.

Nếu dùng bảng điểm có trọng số:

- Thống nhất tiêu chí và thang điểm trước khi chấm.
- Ghi căn cứ cho từng điểm, không chỉ ghi số.
- Không cho điểm cao ở tiêu chí khác bù cho việc vi phạm điều kiện bắt buộc.
- Kiểm tra liệu thay đổi nhỏ ở trọng số có làm đảo lựa chọn hay không.
- Ghi rõ yếu tố chưa biết thay vì giả vờ có độ chính xác cao.

Bảng điểm hỗ trợ người quyết định, không thay thế trách nhiệm của họ.

### Bước 5: Chốt hoặc chuyển thành việc kiểm chứng

Dành khoảng 10 phút cho người có quyền quyết định chọn một trong các kết quả:

- Chọn phương án với căn cứ đã đủ.
- Chọn có điều kiện, chỉ có hiệu lực khi điều kiện được đáp ứng.
- Chưa chọn giải pháp; phê duyệt một phép kiểm chứng nhỏ.
- Chuyển lên cấp phù hợp vì vượt thẩm quyền hoặc còn rủi ro chưa được phép chấp nhận.

“Cần thêm dữ liệu” phải đi kèm dữ liệu nào, ai lấy, lấy bằng cách nào, khi nào có và kết quả nào sẽ làm thay đổi lựa chọn. Nếu không, đó chỉ là trì hoãn.

### Bước 6: Đọc lại kết luận

Dành khoảng 5 phút đọc lại quyết định, hành động, người chịu trách nhiệm và hạn. Hỏi:

> “Phần ghi nhận này có phản ánh đúng quyết định và ý kiến còn bảo lưu của mọi người không?”

Câu hỏi này kiểm tra độ chính xác của biên bản. Nó không ép người chưa đồng ý phải nói rằng họ đã đồng ý.

## 6. Hạ nhiệt mà vẫn giữ trọng tâm

Khi căng thẳng tăng, BA có thể đi theo chuỗi: **dừng cách trao đổi gây hại → diễn đạt lại mối lo → quay về ca cụ thể → xác định bước tiếp theo**.

| Tình huống | Phản hồi có thể dùng |
|---|---|
| Công kích cá nhân | “Ta tạm dừng nhận xét về người xử lý. Anh/chị chỉ giúp phiếu nào và bước nào đang có vấn đề nhé.” |
| Người có quyền lực kết luận sớm | “Đây là phương án anh/chị ưu tiên. Trước khi chốt, tôi xin kiểm tra hai điều kiện bắt buộc còn lại.” |
| Một bên lặp lại ý kiến | “Tôi đã ghi mối lo về tải công việc. Để đánh giá phương án, ta còn cần số lượt xử lý thêm mỗi ngày.” |
| Đội kỹ thuật và nghiệp vụ hiểu khác nhau | “Ta lấy cùng phiếu 20 triệu đồng, đủ chứng từ, rồi mô tả kết quả mong đợi ở từng bước.” |
| Người tham gia im lặng | “Anh/chị có rủi ro nào chưa được ghi nhận không? Có thể bổ sung bằng văn bản sau phiên này.” |

Nếu cuộc trao đổi trở nên thiếu tôn trọng hoặc có dấu hiệu người tham gia không thể nêu vấn đề an toàn, nên tạm dừng, xử lý riêng hoặc mời người phù hợp hỗ trợ. Không dùng áp lực thời hạn để buộc chấp nhận một quyết định chưa rõ rủi ro.

### Khi nào cần chuyển cấp quyết định?

Cần chuyển cấp khi quyền hạn chưa rõ, yêu cầu thay đổi vượt phạm vi, điều kiện bắt buộc bị đòi bỏ qua hoặc người có trách nhiệm chưa chấp nhận rủi ro còn lại.

Một bản chuyển cấp ngắn nên có:

1. Câu hỏi cần quyết định.
2. Điểm đã thống nhất.
3. Điểm chưa thống nhất và ảnh hưởng.
4. Các phương án đủ điều kiện cùng căn cứ.
5. Đề xuất của BA và điều chưa chắc chắn.
6. Người cần quyết định, hạn và tác động nếu chưa quyết định.

Không chuyển tiếp toàn bộ tranh luận rồi yêu cầu lãnh đạo tự tìm vấn đề. Cũng không mô tả một bên là “cản trở” chỉ vì họ nêu rủi ro.

## 7. Tình huống thực hành: bất đồng về luồng duyệt phiếu

### 7.1. Bối cảnh và quy tắc đã xác nhận

Một nhóm đang cải tiến luồng duyệt phiếu chi. Trong tình huống giả lập này, quy tắc nghiệp vụ đã được xác nhận như sau:

1. Trước tiên kiểm tra số tiền phải là **số nguyên dương**, đơn vị đồng.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, **trả lại để bổ sung trước khi chọn cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng: giám đốc duyệt.

“Đủ chứng từ” trong bài đã được đầu mối nghiệp vụ xác định và cung cấp dưới dạng Có/Không. Bài không yêu cầu tự xây thêm danh mục chứng từ hay ngoại lệ.

Có ba quan điểm:

- **Vận hành:** “Phiếu lớn cứ gửi giám đốc ngay, còn chứng từ bổ sung sau để khỏi chờ.”
- **Kiểm soát:** “Phải bảo đảm không chuyển cấp khi phiếu chưa đủ điều kiện.”
- **Kỹ thuật:** “Có thể làm danh sách kiểm tra thủ công trước hoặc xây luồng kiểm soát tự động; cần xác định đúng yêu cầu trước khi ước lượng.”

Người tài trợ trong tình huống được quyền chọn phạm vi thử nghiệm, nhưng không được tự bỏ quy tắc đã xác nhận. BA điều phối và chuẩn bị căn cứ; không tự phê duyệt phương án.

### 7.2. Dữ liệu nền giả lập

Bảng dưới là toàn bộ tám phiếu trong một mẫu quan sát. “Cấp nhận ban đầu” là cấp duyệt mà phiếu được gửi tới lần đầu. Số giờ chờ chỉ được thu thập cho các phiếu hợp lệ, đủ chứng từ ngay từ đầu.

| Phiếu | Số tiền, đồng | Đủ chứng từ? | Xử lý hoặc cấp nhận ban đầu thực tế | Giờ làm việc chờ trước lần xử lý đầu |
|---|---:|---|---|---:|
| P01 | 8.000.000 | Có | Trưởng bộ phận | 2 |
| P02 | 19.999.999 | Có | Giám đốc | 6 |
| P03 | 20.000.000 | Có | Giám đốc | 5 |
| P04 | 35.000.000 | Có | Trưởng bộ phận | 1 |
| P05 | 12.000.000 | Không | Trả bổ sung, chưa chọn cấp | Không áp dụng |
| P06 | 25.000.000 | Không | Giám đốc | Không áp dụng |
| P07 | 0 | Có | Báo số tiền không hợp lệ, chưa chọn cấp | Không áp dụng |
| P08 | 1,5 | Có | Báo số tiền không hợp lệ, chưa chọn cấp | Không áp dụng |

Giả định đo lường của bài:

- P01–P04 đủ điều kiện từ lúc được tiếp nhận.
- Giờ chờ được tính từ lúc đủ điều kiện đến lần cấp nhận ban đầu thực hiện hành động xử lý đầu tiên; cùng một lịch giờ làm việc.
- Đây không phải thời gian tới quyết định duyệt cuối cùng.
- P06 không có giờ chờ hợp lệ vì chưa đủ chứng từ; không được hiểu “Không áp dụng” là 0 giờ.
- Mẫu nhỏ này dùng để luyện phân tích, không đại diện mặc nhiên cho toàn bộ vận hành.

### 7.3. Các phương án đang được nêu

| Phương án | Mô tả |
|---|---|
| A | Dùng danh sách kiểm tra bắt buộc theo đúng thứ tự, nhân viên kiểm tra và chọn cấp, có người rà soát nhật ký |
| B | Xây luồng thực thi ba bước kiểm tra, chặn chọn cấp trước khi đủ điều kiện, ghi nhật ký và thời điểm phục vụ đo lường |
| C | Chỉ dựa vào số tiền để gửi cấp duyệt trước; kiểm tra chứng từ sau |

A và B đều là đề xuất cần kiểm chứng khả năng thực hiện. B chưa có ước lượng công sức, chi phí và lịch triển khai được xác nhận. Không có dữ liệu nào trong đề chứng minh B nhanh hơn hoặc rẻ hơn A.

### 7.4. Nhiệm vụ

Trước khi đọc phần tự đối chiếu, hãy tạo một bản ghi ngắn gồm:

1. Loại bất đồng chính và nhu cầu phía sau từng quan điểm.
2. Một câu hỏi quyết định không vô tình cho phép đổi quy tắc.
3. Kết quả mong đợi cho từng phiếu.
4. Tỷ lệ sai cấp trong nhóm phiếu đủ điều kiện, thời gian chờ trung bình và lỗi cần báo cáo riêng.
5. Phương án nào phải loại khỏi phạm vi quy tắc hiện hành; căn cứ để tiếp tục so sánh các phương án còn lại.
6. Một đề xuất bước tiếp theo, người cần quyết định và điều kiện xem xét lại.
7. Hai tiêu chí nghiệm thu cho ca biên hoặc ca dễ gây tranh luận.

Không tự thêm giả định “phiếu lớn được ưu tiên” hoặc “giám đốc có thể duyệt mọi phiếu”. Nếu muốn đề xuất thay đổi, ghi thành yêu cầu riêng và nêu thẩm quyền cần có.

## 8. Tự đối chiếu tình huống

### 8.1. Phân loại và điều phối

Bất đồng chính nằm ở cách thực hiện quy tắc và sự đánh đổi giữa tốc độ với kiểm soát. Vận hành muốn giảm chờ; kiểm soát muốn ngăn phiếu chưa sẵn sàng đi vào luồng duyệt; kỹ thuật cần yêu cầu rõ để đánh giá tính khả thi.

BA có thể hỏi:

> “Nếu vẫn giữ việc kiểm tra số tiền và chứng từ trước khi chọn cấp, ta có thể giảm chờ ở khâu nào, và cần ghi mốc thời gian nào để kiểm chứng?”

Câu hỏi giữ nguyên giới hạn, nhưng vẫn tạo chỗ cho nhu cầu giảm chờ. Ngược lại, câu “Có đồng ý gửi phiếu lớn lên giám đốc trước không?” đã đặt một phương án vi phạm trình tự thành lựa chọn bình thường.

### 8.2. Kết quả đúng của từng phiếu

| Phiếu | Kết quả mong đợi | Đánh giá thực tế |
|---|---|---|
| P01 | Trưởng bộ phận duyệt | Đúng cấp |
| P02 | Trưởng bộ phận duyệt | Sai cấp |
| P03 | Giám đốc duyệt | Đúng cấp tại ngưỡng 20.000.000 |
| P04 | Giám đốc duyệt | Sai cấp |
| P05 | Trả bổ sung, chưa chọn cấp | Đúng trình tự |
| P06 | Trả bổ sung, chưa chọn cấp | Vi phạm bước chứng từ; chưa được phân cấp |
| P07 | Báo số tiền không hợp lệ, chưa chọn cấp | Đúng bước kiểm tra đầu vào |
| P08 | Báo số tiền không hợp lệ, chưa chọn cấp | Đúng bước kiểm tra đầu vào |

P06 không được coi là đúng chỉ vì số tiền từ 20 triệu đồng trở lên. Quy tắc phân cấp chỉ áp dụng sau khi phiếu hợp lệ và đủ chứng từ.

Một bảng quyết định tóm tắt giúp gỡ bất đồng:

| Số tiền là số nguyên dương? | Đủ chứng từ? | Số tiền | Kết quả |
|---|---|---|---|
| Không | Chưa xét | Chưa xét | Báo số tiền không hợp lệ; chưa chọn cấp |
| Có | Không | Chưa xét ngưỡng | Trả bổ sung; chưa chọn cấp |
| Có | Có | Dưới 20.000.000 | Trưởng bộ phận |
| Có | Có | Từ 20.000.000 | Giám đốc |

Bảng này diễn đạt logic nghiệp vụ để trao đổi và kiểm tra. Khi chuyển sang mô hình DMN hoặc đặc tả hệ thống, cần giữ nguyên thứ tự điều kiện, kiểu dữ liệu và kết quả; không chỉ sao chép hàng phân cấp theo số tiền.

### 8.3. Chỉ số và giới hạn kết luận

Định nghĩa sử dụng trong bài:

**Tỷ lệ sai cấp ban đầu = số phiếu đủ điều kiện được gửi sai cấp lần đầu / số phiếu đủ điều kiện được kiểm tra cấp nhận ban đầu.**

Trong mẫu, nhóm đủ điều kiện là P01–P04. P02 và P04 sai cấp:

- Tỷ lệ sai cấp ban đầu: 2 / 4 = **50%**.
- Thời gian chờ trung bình: (2 + 6 + 5 + 1) / 4 = **3,5 giờ làm việc**.
- Lỗi chọn cấp trước khi đủ điều kiện: **P06**, ghi riêng.
- Nếu báo cáo tỷ lệ chuyển cấp sớm trong nhóm chưa đủ điều kiện, mẫu này có P05–P08, nên kết quả là 1 / 4 = **25%**, với mẫu số phải ghi rõ.

Không cộng P06 vào tử số sai cấp nhưng giữ nguyên mẫu số bốn phiếu đủ điều kiện. Nếu tổ chức muốn một chỉ số tổng hợp về tất cả lỗi định tuyến, phải định nghĩa một chỉ số khác và công bố mẫu số riêng.

Con số chờ 1 giờ của P04 cũng không làm việc gửi sai cấp trở thành chấp nhận được. “Nhanh” và “đúng” là hai điều kiện cần đánh giá đồng thời.

Chưa thể kết luận từ dữ liệu này rằng:

- Tất cả sai cấp đều do nhân viên không hiểu quy tắc.
- Tự động hóa chắc chắn giảm chờ.
- Các phiếu bị trả bổ sung không chịu thời gian chờ.
- Cải tiến đã tạo ra giá trị sau thay đổi.

Để tránh chuyển phần chờ sang ngoài chỉ số, đợt đo thực tế nên ghi thêm thời gian từ lần gửi đầu đến đủ điều kiện, thời gian tới quyết định cuối và số vòng bổ sung. Báo cáo riêng từng giai đoạn, đồng thời giữ một góc nhìn đầu-cuối.

### 8.4. Sàng lọc và bước quyết định hợp lý

C không đáp ứng quy tắc hiện hành: phương án bỏ qua kiểm tra đầu vào và kiểm tra chứng từ trước phân cấp. Không nên cho C điểm tốc độ cao rồi để điểm đó bù cho vi phạm.

A và B có thể tiếp tục được so sánh, nhưng cần kiểm chứng:

- A có thực sự ngăn được người xử lý bỏ bước hay chỉ nhắc nhở?
- B có hỗ trợ đủ trạng thái, quyền thao tác và nhật ký cần thiết không?
- Chi phí xây dựng, công sức vận hành, thời gian triển khai và khả năng quay lại phương án cũ là gì?
- Ai chịu trách nhiệm khi phát hiện chuyển sai hoặc phiếu thiếu thông tin?
- Các mốc thời gian có được ghi đủ và tính nhất quán không?

Với dữ liệu đã cho, kết luận hợp lý là **chưa đủ căn cứ chọn triển khai đầy đủ A hay B**. Có thể đề xuất người tài trợ phê duyệt một bước kiểm chứng nhỏ, chẳng hạn dựng nguyên mẫu B và chạy thử trên dữ liệu giả lập, song song xác nhận công sức vận hành của A. Đây là đề xuất để người có quyền chốt, không phải quyết định BA tự ban hành.

Điều kiện bắt buộc của phép kiểm chứng là giữ nguyên quy tắc và không đưa phiếu thật vào quy trình chưa được phép. Kết quả thử phải cho thấy cả ca biên, ca lỗi, khả năng ghi nhận dữ liệu và hạn chế còn lại. Nếu nguyên mẫu không thể chặn phân cấp sớm, cần xem lại thiết kế chứ không đổi quy tắc để hợp thức hóa.

## 9. Biến kết luận thành hồ sơ có thể thực thi

### 9.1. Nhật ký quyết định

Một bản ghi quyết định tối thiểu có thể dùng mẫu sau:

| Trường | Nội dung cần ghi |
|---|---|
| Mã và câu hỏi | Mã duy nhất, vấn đề cụ thể được giải quyết |
| Trạng thái | Đề xuất / đã phê duyệt / có điều kiện / chưa quyết định / bị thay thế |
| Người quyết định | Tên hoặc vai trò có thẩm quyền, phạm vi quyền đó |
| Quyết định | Chọn gì, áp dụng ở đâu, từ khi nào |
| Căn cứ | Quy tắc, dữ liệu và giới hạn dữ liệu |
| Phương án khác | Phương án đã xét, lý do loại hoặc chưa chọn |
| Giả định và điều kiện | Điều phải đúng trước khi thực hiện |
| Ý kiến còn bảo lưu | Ai chưa đồng ý, lo ngại gì, xử lý thế nào |
| Hành động | Việc, người chịu trách nhiệm, hạn và đầu ra |
| Đo kết quả | Chỉ số, mốc đo, người tổng hợp |
| Xem xét lại | Điều kiện kích hoạt, người chốt lại và thời điểm đánh giá |

Không ghi “mọi người đã thống nhất” nếu chỉ có người tài trợ chọn sau tham vấn. Có thể ghi chính xác: “Người tài trợ phê duyệt thử nghiệm; vận hành còn bảo lưu về công sức bổ sung và sẽ cung cấp số liệu để đánh giá.”

Khi quyết định thay đổi, ghi bản mới và quan hệ thay thế. Không xóa dấu vết để tạo cảm giác nhóm đã luôn nhất trí.

### 9.2. Cập nhật các sản phẩm BA liên quan

Một quyết định về quy trình phải được phản ánh nhất quán:

- **BPMN:** thể hiện bước kiểm tra số tiền, kiểm tra chứng từ, trả bổ sung và phân cấp theo đúng trình tự.
- **Bảng quy tắc hoặc DMN:** giữ rõ điều kiện áp dụng ngưỡng tiền.
- **Yêu cầu chức năng:** không cho chọn cấp khi đầu vào chưa đủ điều kiện.
- **Tiêu chí nghiệm thu:** có ca sai kiểu hoặc sai giá trị, ca thiếu chứng từ và ca tại ngưỡng.
- **Kế hoạch đo:** thống nhất mốc thời gian, phạm vi phiếu và mẫu số.
- **Phân định trách nhiệm:** xác định ai kiểm tra, ai cập nhật quy tắc, hệ thống nào ghi nhận trạng thái và ai xử lý ngoại lệ.

Hai ví dụ tiêu chí nghiệm thu:

1. Với phiếu 25.000.000 đồng nhưng thiếu chứng từ, hệ thống trả về yêu cầu bổ sung và chưa gán cấp duyệt, dù số tiền nằm trong ngưỡng giám đốc.
2. Với phiếu 20.000.000 đồng, là số nguyên dương và đủ chứng từ, hệ thống gán cấp giám đốc; không gán trưởng bộ phận.

Nếu giao diện, mô hình và tiêu chí nghiệm thu mô tả khác nhau, quyết định vẫn chưa được chuyển hóa đầy đủ thành yêu cầu thực thi.

## 10. Theo dõi sau quyết định và các lỗi thường gặp

Sau khi thực hiện, BA cần phân biệt ba mức:

- **Hoàn thành đầu ra:** đã có quy trình, cấu hình hoặc tính năng.
- **Thay đổi hành vi:** người dùng và hệ thống có thực hiện đúng quy trình không?
- **Giá trị đạt được:** sai cấp, thời gian chờ hoặc công sức có được cải thiện theo mục tiêu đã chốt không?

Cùng người chịu trách nhiệm chọn giai đoạn đo, bộ dữ liệu so sánh và ngưỡng xem xét lại. Nếu đề xuất mục tiêu giảm chờ, cần chốt mức giảm và cách so sánh trước khi xem kết quả. Mục tiêu kiểm soát “không chuyển sai cấp trong các ca kiểm tra” không phải bằng chứng rằng hệ thống sẽ không bao giờ sai trong thực tế.

| Lỗi thường gặp | Cách tránh |
|---|---|
| Tranh luận ngay về giải pháp | Chốt câu hỏi, nhu cầu và điều kiện trước |
| Hòa giải bằng cách chia đôi mọi khác biệt | Kiểm tra xem điểm bất đồng có phải điều kiện bắt buộc hay không |
| Coi chức vụ là bằng chứng | Phân biệt quyền quyết định với độ chắc chắn của thông tin |
| Dùng biểu quyết cho vấn đề ngoài thẩm quyền | Chuyển đúng người có quyền, ghi rõ rủi ro |
| Chấm điểm khi chưa thống nhất tiêu chí | Chốt điều kiện loại và thang điểm trước |
| Chọn phương án dựa trên lợi ích chưa đo | Ghi dự báo là giả định và thiết kế phép kiểm chứng |
| Gọi im lặng là đồng thuận | Xác nhận cách ra quyết định và ghi ý kiến bảo lưu |
| Ghi “sẽ xem lại” nhưng không có người hay hạn | Chỉ rõ điều kiện kích hoạt, người xử lý và mốc đánh giá |
| Chỉ đo đoạn nhanh nhất của quy trình | Báo cáo cả giai đoạn và góc nhìn đầu-cuối |

## 11. Checklist trước khi kết thúc một bất đồng

- [ ] Câu hỏi quyết định đủ rõ và không lẫn nhiều phạm vi.
- [ ] Người có thẩm quyền đã được xác định.
- [ ] Mối lo của các bên chịu tác động đã được ghi đúng.
- [ ] Dữ kiện, diễn giải, dự báo và ưu tiên được tách biệt.
- [ ] Phương án vi phạm điều kiện bắt buộc không được bù điểm.
- [ ] Chỗ thiếu căn cứ có người kiểm chứng và hạn.
- [ ] Quyết định hoặc trạng thái chưa quyết định được ghi chính xác.
- [ ] Ý kiến chưa đồng thuận và rủi ro còn lại không bị che đi.
- [ ] Yêu cầu, mô hình và tiêu chí nghiệm thu được cập nhật nhất quán.
- [ ] Có người đo kết quả và điều kiện mở lại quyết định.

Điều phối tốt không nhất thiết làm mọi người cùng thích một phương án. Kết quả cần đạt là mọi bên hiểu điều gì đã được quyết định, ai chịu trách nhiệm, căn cứ nào dẫn tới lựa chọn và khi nào tổ chức cần xem lại.
