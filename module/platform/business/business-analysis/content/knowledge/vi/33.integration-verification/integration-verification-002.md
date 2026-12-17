# Đọc hợp đồng API từ góc nhìn nghiệp vụ

Một API có thể nhận đúng cấu trúc dữ liệu nhưng vẫn tạo kết quả nghiệp vụ sai. Hai bên cùng hiểu trường “trạng thái” là một chuỗi không có nghĩa họ cùng hiểu thời điểm trạng thái có hiệu lực, ai được quyền cập nhật và một phản hồi thành công đã bảo đảm điều gì.

Đọc hợp đồng API từ góc nhìn nghiệp vụ là lần theo **ý nghĩa dữ liệu, điều kiện thực hiện, kết quả, trách nhiệm và cách xác định sự thật khi có ngoại lệ**. BA không cần thay kỹ thuật viết cơ chế truyền tin. BA cần nhận ra những điểm mà khác biệt cách hiểu có thể làm sai đơn hàng, tiền, quyền hoặc báo cáo, rồi phối hợp làm rõ trước khi dùng hợp đồng để triển khai và nghiệm thu.

Bài học thuộc chương **Kiểm chứng tích hợp** của BUSINESS_ANALYSIS, kết nối đặc tả yêu cầu, phân định trách nhiệm giữa hệ thống và đối soát dữ liệu. Các đường dẫn, tên trường, mã phản hồi, quy tắc tiếp nhận và bộ dữ liệu dưới đây là **hợp đồng giả lập phục vụ học tập**. Chúng không mô tả một API của nhà cung cấp thật và không phải một tiêu chuẩn chung buộc mọi API có cùng ý nghĩa.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Tìm được tác vụ và kết quả nghiệp vụ đằng sau một thao tác API.
- Đọc tên trường, kiểu, đơn vị, mã định danh, thời điểm và trạng thái theo ngữ nghĩa, không chỉ theo cấu trúc.
- Phân biệt đã nhận yêu cầu, đã lưu, đã xử lý và đã hoàn tất tác động nghiệp vụ.
- Nhận ra rủi ro từ bản gửi lại, thứ tự nhận khác thứ tự nghiệp vụ, sự kiện còn thiếu và kết quả chưa biết.
- Xác định cách đối soát theo mã vận đơn và mã sự kiện, với một nguồn kỳ vọng độc lập.
- Ghi câu hỏi làm rõ, tiêu chí kiểm chứng và trách nhiệm cho những phần hợp đồng còn thiếu.

## 2. Hợp đồng API cần nói rõ điều gì?

Hợp đồng API là sự thống nhất về cách các bên tương tác: điều kiện được gọi, cấu trúc và nghĩa dữ liệu, kết quả có thể nhận, lỗi, giới hạn và nghĩa vụ của mỗi bên. Nó có thể nằm trong tài liệu mô tả máy đọc được, bảng dữ liệu, sơ đồ tương tác và các thỏa thuận vận hành có liên kết.

Một danh sách đường dẫn và ví dụ JSON thường chưa đủ. BA cần tìm các lớp sau:

| Lớp | Câu hỏi nghiệp vụ | Ví dụ điều dễ hiểu sai |
|---|---|---|
| Mục đích | Thao tác hỗ trợ việc gì, ai cần kết quả? | Nhận sự kiện giao hàng hay ra lệnh giao hàng? |
| Điều kiện | Ai được gọi, với đối tượng/trạng thái nào? | Có đăng nhập không đồng nghĩa được cập nhật mọi vận đơn |
| Dữ liệu | Trường này biểu diễn gì, lấy từ đâu và theo đơn vị nào? | Mã sự kiện chỉ duy nhất trong một vận đơn hay toàn hệ thống? |
| Kết quả | Phản hồi khẳng định đến bước nào? | Đã lưu vào nơi tiếp nhận khác với đã cập nhật trạng thái đơn |
| Tác động | Dữ liệu hoặc công việc nào thay đổi? | Nhận lại một sự kiện có gửi thêm thông báo hoặc ghi nhận doanh thu lần nữa không? |
| Ngoại lệ | Nếu lỗi, chậm, trùng, xung đột hoặc mất phản hồi thì sao? | Timeout chưa chứng minh phía kia chưa xử lý |
| Đối soát | Làm sao phát hiện thiếu/sai và bên nào điều tra? | Đếm số bản nhận chưa biết có đủ sự kiện duy nhất không |
| Thay đổi/vận hành | Khi hợp đồng đổi, giới hạn bị vượt hoặc phụ thuộc lỗi thì làm gì? | Mã trạng thái mới khiến bên nhận hiểu thành một nghĩa cũ |

Không phải BA tự quyết định mọi chi tiết. BA làm rõ ảnh hưởng và nguồn cần xác nhận; chủ quy trình xác nhận nghĩa nghiệp vụ, bên sở hữu giao tiếp xác nhận cam kết, kỹ thuật giải thích cơ chế và kiểm thử xây bằng chứng.

## 3. Trình tự đọc từ công việc đến ngoại lệ

Có thể đi qua hợp đồng theo thứ tự sau:

1. Xác định đây là lệnh yêu cầu thực hiện một việc, truy vấn thông tin hay thông báo về việc đã xảy ra.
2. Nêu một câu kết quả mong muốn mà người dùng hoặc hệ thống khác dựa vào.
3. Tìm đối tượng, mã định danh và phạm vi quyền.
4. Đọc trường bắt buộc, kiểu, đơn vị, giới hạn, giá trị rỗng và nghĩa của từng mã.
5. Xác định các mốc thời gian và thứ tự nghiệp vụ.
6. Đọc phản hồi thành công: đã bảo đảm điều gì, chưa bảo đảm điều gì?
7. Đọc lỗi và kết quả chưa biết; kiểm tra trách nhiệm gửi lại/tra cứu.
8. Đi qua gửi trùng, đến muộn, xung đột và thiếu dữ liệu.
9. Tìm nguồn đối soát và cách xử lý sai lệch.
10. Ghi điểm còn thiếu, người cần trả lời và bằng chứng nghiệm thu.

Không nhất thiết đọc hết mọi tài liệu kỹ thuật theo cùng độ sâu. Cần đọc đủ phần ảnh hưởng đến nghĩa vụ nghiệp vụ và quyết định đang thực hiện. Nếu một thuật ngữ hoặc một sơ đồ cơ chế chưa hiểu, yêu cầu giải thích bằng tình huống và tác động thay vì suy đoán từ tên gọi.

## 4. Hợp đồng giả lập xuyên suốt: nhận sự kiện giao hàng

### 4.1. Mục đích và phạm vi

Giả định có bên gửi **Carrier-A** và bên nhận **Order-App**. Carrier-A gửi thông báo sự kiện của vận đơn; Order-App tiếp nhận để cập nhật hành trình, theo dõi trạng thái và đối soát. Đây là thông báo việc đã xảy ra theo nguồn, không phải lệnh yêu cầu Order-App tự tạo một lần giao hàng.

Đường dẫn giả lập:

    POST /integration/delivery-events

Các quy tắc dưới đây là **giả định của hợp đồng học tập phiên bản 0.3**:

- Phạm vi chỉ có một bên gửi Carrier-A, với danh tính và phạm vi vận đơn đã được xác thực/cho phép theo cơ chế riêng. Bài không đặt ra một giao thức xác thực cụ thể.
- Mã sự kiện ổn định khi gửi lại và duy nhất trong phạm vi một mã vận đơn. Khóa nghiệp vụ đối soát là cặp **trackingNumber + eventId**.
- Carrier-A cung cấp sequenceNo nguyên dương, duy nhất và có thứ tự đáng tin cậy cho các sự kiện hành trình trong phạm vi ví dụ. Số lớn hơn tương ứng vị trí nghiệp vụ sau hơn; không lấy thứ tự nhận làm thứ tự nghiệp vụ.
- Sự kiện có thể đến lại, đến khác thứ tự hoặc chưa đến ở thời điểm đối soát. Không giả định mọi sự kiện được giao đúng một lần.
- Bản gửi lại cùng cặp khóa và cùng nội dung nghiệp vụ không tạo thêm tác động nghiệp vụ. Các lần nhận vẫn có thể được ghi để vận hành.
- Cùng cặp khóa nhưng khác nội dung nghiệp vụ là xung đột phải được phát hiện; không âm thầm ghi đè.
- Mọi thời điểm trong mẫu dùng UTC với hậu tố Z. Cách hiển thị theo múi giờ người dùng là bước khác, không làm đổi thời điểm đã xảy ra.

Nếu mở rộng sang nhiều hãng hoặc nhiều không gian mã vận đơn, phải xác nhận phạm vi khóa và việc chuẩn hóa. Không mặc định hai trường đủ duy nhất cho mọi hệ thống. Trong phạm vi một bên gửi của bài, cặp mã vận đơn/mã sự kiện là khóa được thống nhất.

### 4.2. Yêu cầu JSON minh họa

    {
      "trackingNumber": "VN-701",
      "eventId": "E3",
      "sequenceNo": 3,
      "eventType": "DELIVERED",
      "occurredAt": "2027-04-12T08:30:00Z"
    }

Ý nghĩa nghiệp vụ: nguồn Carrier-A thông báo sự kiện E3, vị trí thứ ba của hành trình VN-701, loại giao thành công, xảy ra lúc 08:30 UTC. Nó không nói bản này được Order-App nhận lúc 08:30 và không tự chứng minh các sự kiện trước đã được nhận.

Ví dụ JSON giúp đọc cấu trúc nhưng không mô tả mọi giá trị hợp lệ. Cần từ điển, điều kiện và kết quả lỗi để biết những gì ví dụ không nêu.

## 5. Đọc từ điển dữ liệu theo ý nghĩa

| Trường | Kiểu trong mẫu | Nghĩa và quy tắc giả lập | Câu hỏi BA cần bảo đảm đã được trả lời |
|---|---|---|---|
| trackingNumber | Chuỗi | Mã vận đơn do Carrier-A cấp, bắt buộc | Có giữ số 0 đầu không? Có phân biệt hoa/thường/khoảng trắng? Thuộc phạm vi bên gửi nào? |
| eventId | Chuỗi | Mã một sự kiện nghiệp vụ, ổn định qua gửi lại, bắt buộc | Ai tạo? Duy nhất trong phạm vi nào? Khi sửa nội dung có được dùng lại mã không? |
| sequenceNo | Số nguyên | Nguyên dương, vị trí nghiệp vụ từ nguồn, bắt buộc | Có đáng tin cậy không? Có lặp, thiếu, điều chỉnh hoặc bắt đầu từ số khác không? |
| eventType | Chuỗi trong tập mã | Một trong RECEIVED, OUT_FOR_DELIVERY, DELIVERED của phiên bản mẫu | Mỗi mã có nghĩa gì? Một loại sự kiện có thể xuất hiện nhiều lần không? Mã mới xử lý thế nào? |
| occurredAt | Chuỗi thời điểm | Thời điểm nghiệp vụ xảy ra tại nguồn, UTC, bắt buộc | Ai ghi? Độ tin cậy đồng hồ? Sự kiện đến muộn có giữ nguyên thời điểm gốc không? |

Các câu hỏi ở cột cuối là hướng rà soát. Không phải mọi câu đã được hợp đồng mẫu trả lời đầy đủ. Đối với ví dụ chạy ở bài, các mã đã được chuẩn hóa đúng như bảng và thời điểm đáng tin cậy; quy tắc chuẩn hóa/giới hạn chuỗi trong triển khai thật vẫn cần xác nhận.

### 5.1. Mã định danh không phải một con số để tính toán

Mã vận đơn có thể chứa ký tự hoặc số 0 đầu. Nếu một bên tự chuyển chuỗi sang số, nó có thể làm mất nhận dạng. Hợp đồng cần nói rõ dạng chuẩn và bên chịu trách nhiệm chuẩn hóa, thay vì hai bên tự cắt khoảng trắng hoặc đổi hoa/thường theo cách khác nhau.

Hai mã eventId bằng nhau ở hai vận đơn không mặc định là cùng sự kiện. Trong mẫu, khóa là cặp trackingNumber/eventId. Ngược lại, hai bản có cùng cặp mã nhưng khác nội dung không phải hai sự kiện mới được tự động cộng; đó là xung đột theo quy tắc đã nêu.

### 5.2. Bắt buộc, rỗng và không có không tự đồng nghĩa

“Bắt buộc” cần cho biết trường phải xuất hiện và giá trị nào được phép. Một trường có trong JSON nhưng mang null, chuỗi rỗng hoặc khoảng trắng có thể vẫn không có giá trị nghiệp vụ. Nếu hợp đồng chỉ ghi kiểu chuỗi mà không có điều kiện, BA cần hỏi chứ không tự coi mọi chuỗi là mã hợp lệ.

Trong hợp đồng học tập, năm trường trên phải có giá trị nghiệp vụ hợp lệ. Nếu thiếu hoặc không hợp lệ, yêu cầu không được ghi thành một sự kiện hành trình đã chấp nhận. Cách trả chi tiết lỗi và giới hạn chuỗi cần được chốt trong đặc tả thực thi.

### 5.3. Cùng kiểu dữ liệu chưa đủ cùng đơn vị

Với một hợp đồng có tiền, phải làm rõ đồng tiền, đơn vị, độ chính xác và điều kiện hợp lệ. Giá trị 900000 có thể mang nghĩa khác nếu một bên hiểu đồng, bên kia hiểu một đơn vị nhỏ hơn hoặc một loại tiền khác. Không lấy tên trường amount làm bằng chứng đơn vị đã thống nhất.

Với thời lượng, cần biết giây hay mili giây; với thời điểm, cần biết múi giờ và nguồn. Quy tắc nghiệp vụ “số tiền là số nguyên dương” và cách biểu diễn trong giao tiếp là hai phần liên kết, không tự làm tròn để vừa kiểu dữ liệu.

## 6. Đọc trạng thái và thứ tự nghiệp vụ

Trong hợp đồng mẫu, các mã có nghĩa:

| eventType | Ý nghĩa trong ca học tập | Điều không tự suy ra |
|---|---|---|
| RECEIVED | Hãng đã tiếp nhận vận đơn | Order-App đã nhận mọi sự kiện hoặc khách đã nhận hàng |
| OUT_FOR_DELIVERY | Hàng đang được đưa đi giao trong hành trình mẫu | Chắc chắn sẽ giao thành công hoặc đây là lần đi giao duy nhất trong mọi quy trình |
| DELIVERED | Nguồn thông báo giao thành công | Đã đối soát đủ lịch sử, đã thu tiền hoặc đã hoàn tất mọi nghĩa vụ đơn hàng |

Một enum chỉ liệt kê mã hợp lệ, chưa giải thích đầy đủ điều kiện chuyển trạng thái, sự kiện điều chỉnh hoặc quan hệ với đơn hàng. BA cần hỏi những điều đó khi chúng ảnh hưởng nghiệp vụ.

### 6.1. Quy tắc cập nhật trong phạm vi ví dụ

Để có thể kiểm chứng một luồng cụ thể, **giả định bổ sung**: với ba sự kiện hành trình không có điều chỉnh trong bài, Order-App hiển thị trạng thái từ sự kiện có sequenceNo cao nhất đã chấp nhận của từng vận đơn; sự kiện thứ tự thấp đến muộn được lưu vào lịch sử nhưng không làm lùi trạng thái. Khi phát hiện thiếu theo nguồn kỳ vọng, trạng thái đối soát còn thiếu được thể hiện riêng.

Theo quy tắc này, nhận E3 trước E2 có thể cho hiển thị giao thành công nhưng vẫn báo lịch sử còn thiếu E2. Hai thông tin trả lời hai câu hỏi khác nhau: trạng thái mới nhất đã biết và độ đầy đủ của dữ liệu nhận.

Quy tắc trên không được suy rộng thành “mọi hệ thống luôn lấy số lớn nhất”. Nếu có hủy giao, đính chính, hoàn hàng, nhiều lần giao hoặc sequenceNo không đáng tin, cần hợp đồng và mô hình trạng thái khác được xác nhận. Không tự xếp thứ tự trạng thái bằng bảng chữ cái hoặc con số mã.

### 6.2. Các mốc thời gian cần tách

- **occurredAt:** thời điểm nghiệp vụ theo nguồn.
- **receivedAt:** thời điểm bên nhận có bản gửi, do bên nhận ghi.
- **storedAt:** thời điểm bản ghi tiếp nhận được lưu bền vững theo cam kết mẫu.
- **appliedAt:** thời điểm xử lý nghiệp vụ được áp dụng theo kết quả thực tế.

Một sự kiện đến muộn có occurredAt sớm nhưng receivedAt muộn. Nếu cần đo độ trễ giữa hai hệ thống, phải kiểm tra đồng hồ và chất lượng dữ liệu; lấy hiệu hai dấu thời gian không đủ bảo đảm phép đo đáng tin. Không thay occurredAt bằng receivedAt để báo lịch sử trông theo thứ tự nhận.

## 7. Đọc phản hồi: thành công ở bước nào?

Đây là điểm dễ gây hiểu sai nhất khi phối hợp tích hợp. Một mã phản hồi không tự cho biết mọi tác động nghiệp vụ đã hoàn tất; cần đọc cam kết của thao tác trong đúng hợp đồng.

### 7.1. Quy tắc tiếp nhận của hợp đồng học tập

Giả định Order-App kiểm tra danh tính/phạm vi gọi và cấu trúc/nghĩa dữ liệu trước khi chấp nhận một sự kiện. Chỉ khi đã lưu bền vững sự kiện vào nơi tiếp nhận, nó mới trả kết quả tiếp nhận mới dưới đây. Xử lý cập nhật hành trình được thực hiện sau và có trạng thái riêng.

| Kết quả/mã mẫu | Nghĩa được cam kết trong bài | Nghĩa không được tự gán |
|---|---|---|
| 202, NEW | Sự kiện mới hợp lệ đã được lưu tiếp nhận; có receiptId; xử lý nghiệp vụ có thể còn chờ | Trạng thái vận đơn đã được cập nhật hoặc đối soát đã đủ |
| 200, DUPLICATE | Cùng cặp khóa, cùng nội dung nghiệp vụ đã có; trả liên kết về bản tiếp nhận hiện hữu, không tạo tác động mới vì bản gửi lại | Bản gốc chắc chắn đã áp dụng xong hoặc không có lỗi xử lý |
| 400, INVALID_EVENT | Dữ liệu không đáp ứng hợp đồng mẫu; không được chấp nhận thành một sự kiện mới của yêu cầu này | Người dùng nghiệp vụ phải tự sửa dữ liệu nguồn mà không có trách nhiệm rõ |
| 401/403 | Không xác thực được hoặc không được phép trong phạm vi theo cơ chế mẫu | Bên gọi được phép thử mọi vận đơn hoặc được tiết lộ dữ liệu hiện hữu |
| 409, EVENT_CONFLICT | Cùng cặp khóa nhưng khác nội dung nghiệp vụ; yêu cầu mới không ghi đè sự kiện cũ | Được tự tạo mã mới để hợp thức hóa thay đổi cùng sự kiện |
| 503, OUTCOME_UNKNOWN | Có sự cố khiến bên gọi chưa biết yêu cầu đã được lưu/áp dụng đến đâu; cần tra cứu/đối soát và gửi lại theo quy tắc | Chắc chắn chưa có dữ liệu hoặc chắc chắn chưa có tác động |

Đây là **quy ước của API giả lập**, không phải bảng ý nghĩa bắt buộc cho mọi API dùng các mã đó. Với một nhà cung cấp thật, đọc nội dung phản hồi, điều kiện và cam kết cụ thể; nếu tài liệu không rõ, ghi câu hỏi cần xác nhận.

### 7.2. Phản hồi mới được lưu, còn chờ xử lý

    {
      "receiptId": "RC-701-E3",
      "trackingNumber": "VN-701",
      "eventId": "E3",
      "disposition": "NEW",
      "receiptState": "STORED",
      "processingState": "PENDING"
    }

Trong mẫu, receiptState nói về tiếp nhận; processingState nói về xử lý sau tiếp nhận. Các trạng thái xử lý là PENDING, APPLIED hoặc FAILED, với định nghĩa chi tiết cần được quản lý cùng hợp đồng. APPLIED nghĩa là tác động thuộc phạm vi xử lý sự kiện đã hoàn tất; nó không chứng minh mọi sự kiện kỳ vọng khác đã đến.

Khi trả bản trùng, disposition là DUPLICATE, receiptId liên kết cùng bản đã có và processingState phản ánh trạng thái hiện hành của bản gốc tại thời điểm trả. Nó có thể vẫn PENDING hoặc FAILED; không tự đổi thành APPLIED chỉ để trả “thành công”.

Phản hồi phải cho phép nối lại với yêu cầu. receiptId hỗ trợ tra cứu lần tiếp nhận; cặp mã vận đơn/mã sự kiện hỗ trợ nhận dạng sự kiện nghiệp vụ; mã theo dõi kỹ thuật của lần gọi, nếu có, hỗ trợ điều tra truyền tin. Không dùng thay các mã cho nhau mà không hiểu phạm vi.

### 7.3. Câu hỏi trách nhiệm sau phản hồi tiếp nhận

Nếu đã trả NEW/STORED nhưng processingState sau đó FAILED, bên nào phát hiện, thông báo, xử lý lại và xác nhận kết quả? Hợp đồng còn cần cơ chế tra cứu hoặc thông báo kết quả sau tiếp nhận, cùng trách nhiệm vận hành.

Trong ví dụ, giả định có kênh tra cứu được phép theo cặp mã/receiptId. Chỉ những tài khoản được quyền với vận đơn mới được tra cứu. Tần suất, thời hạn lưu, giới hạn gọi và cách xử lý lỗi chưa được đặt con số trong bài; chúng là các điểm phải xác nhận trước khi dựa vào kênh đó để vận hành thật.

Nếu kết quả tra cứu là chưa tìm thấy ở một thời điểm, cần hiểu độ trễ và phạm vi của nguồn tra cứu; không tự coi đó là chứng minh vĩnh viễn rằng yêu cầu cũ chưa xảy ra. Gửi lại phải giữ nhận dạng sự kiện và tuân theo cơ chế đã thống nhất.

## 8. Gửi lại, gửi trùng và xung đột là những tình huống khác nhau

### 8.1. Cùng sự kiện, nhiều lần truyền

Mạng hoặc phần mềm gửi có thể gửi lại một sự kiện khi chưa nhận phản hồi. Hợp đồng cần định nghĩa việc gửi lại có giữ nguyên mã và nội dung nghiệp vụ không, và bên nhận bảo vệ những tác động nào.

Trong mẫu, nhận lại cùng VN-701/E3 và cùng nội dung không tạo sự kiện thứ hai hoặc phát tác động nghiệp vụ lần nữa. Vẫn có thể ghi thêm một bản nhận kỹ thuật để đếm số lần gửi và điều tra.

“Tác động không lặp” cần có phạm vi: cập nhật hành trình, thông báo, tác vụ sau giao hoặc số liệu tổng hợp nào được bảo vệ? Không chỉ đếm một dòng lưu nội bộ rồi kết luận mọi tác động ở các hệ thống sau đều không lặp.

### 8.2. Cùng khóa, khác nội dung

Nếu VN-701/E3 ban đầu là DELIVERED lúc 08:30 nhưng bản sau cùng khóa là OUT_FOR_DELIVERY lúc 08:15, theo hợp đồng mẫu đây là xung đột. Bên nhận không tự ghi đè và không tự tăng eventId để biến nó thành sự kiện hợp lệ mới.

Cần xác định quy trình sửa/đính chính theo thẩm quyền, có lịch sử và tác động được kiểm soát. Quy trình đó chưa được cung cấp trong bài, nên không tự đặt rằng “luôn lấy bản mới nhất” hoặc “luôn bỏ bản sau” đủ cho mọi trường hợp. Xung đột phải được ghi và đưa đúng đầu mối xử lý.

“Nội dung giống nhau” cần dựa trên các trường nghiệp vụ đã thống nhất, không chỉ so sánh nguyên văn chuỗi JSON. Thứ tự trường trong ví dụ không tạo một ý định nghiệp vụ khác. Quy tắc chuẩn hóa, trường bổ sung và thời gian truyền cần được làm rõ cùng kỹ thuật để nhận dạng nhất quán.

### 8.3. Chưa nhận kết quả không đồng nghĩa chưa xử lý

Nếu phản hồi bị mất sau khi bên nhận đã lưu, bên gửi có thể không biết kết quả. Gửi lại với cùng nhận dạng trong phạm vi bảo vệ của hợp đồng cho phép nối về cùng sự kiện; tự tạo mã mới có thể làm nó thành một sự kiện khác trong mắt bên nhận.

Cần chốt giới hạn lưu nhận dạng và lịch sử. Nếu một bên xóa dấu vết quá sớm nhưng bên kia vẫn có thể gửi lại, cam kết không lặp có thể không còn đủ cơ sở. Thời hạn phải xuất phát từ nhu cầu, hợp đồng và chính sách có thẩm quyền; không tự đặt một số ngày chuẩn cho mọi tích hợp.

### 8.4. Lỗi dữ liệu và lỗi tạm thời cần cách xử lý khác

Một bản sai mã sự kiện, thiếu vận đơn hoặc dùng loại không được hỗ trợ không trở nên đúng chỉ vì gửi lại nhiều lần. Một kết quả chưa biết hoặc sự cố tạm thời lại có thể cần tra cứu và gửi lại có kiểm soát.

Hợp đồng cần chỉ rõ bên nào sửa nguồn, bên nào điều tra, khi nào được gửi lại, có giữ mã không và khi nào cần chuyển xử lý thủ công. Không khuyên “mọi lỗi đều thử lại ngay” hoặc “mọi lỗi đều bỏ” khi chưa đọc nghĩa cụ thể.

## 9. Đối soát dữ liệu đến khác thứ tự, gửi trùng và còn thiếu

### 9.1. Bộ EVT-01 giả lập

Tất cả thời điểm trong bảng cùng ngày **12/04/2027, UTC**. Thời điểm chốt lượt đối soát đầu là **08:35**.

Nguồn Carrier-A cung cấp một danh mục kỳ vọng độc lập, xác nhận trong cửa sổ này có:

- VN-701: E1, E2, E3.
- VN-702: E1.

Tổng **bốn cặp khóa nghiệp vụ kỳ vọng**. VN-701/E1 và VN-702/E1 là hai sự kiện khác nhau vì thuộc hai vận đơn. Danh mục nguồn là giả định của ca; không phải khả năng mọi API thật đều có.

Bảng các lần nhận, gồm một lần đến sau thời điểm chốt:

| Lần nhận | Vận đơn | eventId | sequenceNo | eventType | occurredAt | receivedAt |
|---|---|---|---:|---|---|---|
| L1 | VN-701 | E1 | 1 | RECEIVED | 08:00 | 08:02 |
| L2 | VN-702 | E1 | 1 | RECEIVED | 08:03 | 08:04 |
| L3 | VN-701 | E3 | 3 | DELIVERED | 08:30 | 08:31 |
| L4 | VN-701 | E3 | 3 | DELIVERED | 08:30 | 08:34 |
| L5 | VN-701 | E2 | 2 | OUT_FOR_DELIVERY | 08:15 | 08:40 |

L4 có cùng nội dung nghiệp vụ với L3. L5 chưa tồn tại ở bên nhận lúc 08:35; nó được đưa vào bộ đề để phân tích một lượt cập nhật sau. Giả định không có sự kiện ngoài danh mục hoặc xung đột khác.

### 9.2. Kết quả đúng ở 08:35

- Có **bốn bản nhận kỹ thuật** L1–L4.
- Có **ba sự kiện nghiệp vụ duy nhất**: VN-701/E1, VN-702/E1, VN-701/E3.
- Có **một bản nhận lại cùng nội dung**, là L4 của VN-701/E3.
- Cặp **VN-701/E2 chưa tìm thấy ở bên nhận** so với danh mục kỳ vọng.

Nếu cần chỉ số bao phủ của đúng danh mục này, tỷ lệ đã nhận duy nhất là 3/4 = **75%**. Tỷ lệ đó phụ thuộc nguồn kỳ vọng và thời điểm chốt; không gọi nó là tỷ lệ giao hàng thành công hay tính sẵn sàng API.

Tổng bốn bản nhận bằng tổng bốn cặp kỳ vọng không chứng minh đủ dữ liệu. Một bản trùng đã che một sự kiện còn thiếu. Ngược lại, nếu gộp chỉ theo eventId, hai sự kiện E1 của hai vận đơn sẽ bị gộp sai và số duy nhất sẽ bị giảm.

### 9.3. Trạng thái hành trình và trạng thái đối soát

Theo quy tắc giả lập tại mục 6, VN-701 có thể hiển thị DELIVERED từ sequenceNo 3 đã nhận, nhưng vẫn có dấu hiệu chưa đủ lịch sử đối soát vì E2 chưa thấy. VN-702 ở RECEIVED.

Để khẳng định dữ liệu đã được áp dụng, cần biết processingState của các bản tương ứng; riêng bảng receivedAt chỉ chứng minh các lần nhận theo dữ liệu đề. Không tự suy rằng một sự kiện có trong bảng nhận đã được xử lý xong. Các kỳ vọng trạng thái ở đây là kết quả phải có **sau khi các sự kiện tương ứng được áp dụng thành công**.

Một API hoặc màn hình chỉ có một trường “status” có thể trộn trạng thái vận đơn, tiếp nhận, xử lý và đối soát. BA cần yêu cầu định nghĩa rõ hoặc tách các nghĩa khi cần, thay vì để người dùng đọc một mã như thể tất cả đều hoàn tất.

### 9.4. Cập nhật khi E2 đến lúc 08:40

Sau khi nhận L5, có năm bản nhận và bốn sự kiện duy nhất; danh mục bốn cặp đã có mặt đầy đủ ở bên nhận, nếu không có lỗi chất lượng khác. Bao phủ danh mục thành 4/4 = **100%** cho lượt đối soát mới.

E2 đến sau E3 nhưng sequenceNo thấp hơn, nên trong phạm vi quy tắc mẫu nó bổ sung lịch sử mà không làm trạng thái VN-701 lùi từ DELIVERED về OUT_FOR_DELIVERY sau khi áp dụng. Giữ dấu vết nhận muộn và kết quả lượt 08:35; không viết lại rằng tại 08:35 dữ liệu đã đủ.

“Chưa thấy lúc chốt” không tự chứng minh mất vĩnh viễn hoặc lỗi của một bên cụ thể. Nếu E2 chưa đến, cần tra cứu/đối soát theo cơ chế đã thống nhất và ghi kết quả còn mở. Sự xuất hiện của khoảng trống sequenceNo là dấu hiệu cần kiểm tra; nguồn danh mục độc lập mới xác nhận trong ca này E2 thực sự thuộc tập kỳ vọng.

## 10. Đọc điều kiện quyền và trách nhiệm giữa các hệ thống

### 10.1. Có thông tin xác thực chưa đủ quyền với mọi đối tượng

BA cần biết bên gọi là ai, được gửi sự kiện cho vận đơn nào và bên nhận kiểm tra phạm vi ở đâu. Một trường trackingNumber hợp lệ về cấu trúc vẫn có thể nằm ngoài phạm vi mà nguồn được phép cập nhật.

Cơ chế kỹ thuật cụ thể thuộc thiết kế bảo mật, nhưng kết quả cần bảo vệ phải rõ: một bên không có quyền không được làm thay đổi hành trình của vận đơn ngoài phạm vi; phản hồi cũng không được tiết lộ thông tin hiện hữu vượt quyền được cho phép. Bài không tự đặt một chính sách chia sẻ dữ liệu cho mọi tổ chức.

Trong hợp đồng giả lập, xử lý xác thực/phạm vi diễn ra trước khi trả thông tin về sự kiện hiện hữu. Không dùng khả năng tra cứu trùng để bên không có quyền dò danh sách vận đơn hoặc kết quả giao. Kiểm chứng cần dùng cả ca được phép và không được phép trong phạm vi chính sách đã được xác nhận.

### 10.2. Phân định người giữ nguồn và người giữ trạng thái xử lý

| Thông tin/công việc | Bên có trách nhiệm theo giả định mẫu | Điều cần xác nhận trong hợp đồng thật |
|---|---|---|
| Mã vận đơn, mã sự kiện và nội dung nguồn | Carrier-A tạo và chịu trách nhiệm giải thích dữ kiện nguồn | Nguồn nào có thẩm quyền, quy trình sửa/đính chính |
| Dấu thời gian nhận/lưu và xử lý nội bộ | Order-App ghi và cung cấp trạng thái trong phạm vi được phép | Độ trễ tra cứu, độ đầy đủ, thời hạn lưu |
| Gửi lại khi không biết đã tiếp nhận chưa | Carrier-A thực hiện theo quy tắc gửi lại ổn định đã thống nhất | Giới hạn, vòng đời nhận dạng, chuyển cấp điều tra |
| Xử lý sau khi đã nhận bền vững | Order-App theo dõi và xử lý trạng thái PENDING/FAILED | Cảnh báo, thời gian xử lý, thông báo kết quả và người tiếp nhận |
| Đối soát thiếu/khác dữ liệu | Hai đầu mối phối hợp trên danh mục và trạng thái có phiên bản | Ai khởi tạo, nguồn kỳ vọng, thời điểm chốt và điều kiện đóng |
| Quyết định sửa nghiệp vụ khi xung đột | Người có thẩm quyền về dữ kiện/quy trình, không mặc định BA | Phạm vi được sửa, tác động sau đó và dấu vết cần giữ |

Cần điền đầu mối cụ thể và mốc xử lý trong dự án thật. Một bảng ghi tên hệ thống chưa bảo đảm có người nhận việc khi xảy ra sự cố.

Nếu không phân định được phần sau tiếp nhận, hai bên có thể cùng cho rằng bên kia sẽ gửi lại hoặc tự xử lý. Nếu cả hai tự gửi/tạo lại mà không giữ nhận dạng, có thể tạo tác động lặp. Nếu cả hai cùng chờ, sự kiện đã nhận nhưng xử lý lỗi có thể bị bỏ quên.

## 11. Giới hạn vận hành và thay đổi cũng có nghĩa nghiệp vụ

Một hợp đồng có thể mô tả cấu trúc đúng nhưng thiếu cách hoạt động ở tải, dữ liệu hoặc thời gian thực tế. BA cần hỏi những giới hạn có ảnh hưởng công việc, thay vì tự điền một cấu hình kỹ thuật.

| Nội dung | Câu hỏi nghiệp vụ/kiểm chứng |
|---|---|
| Giới hạn gọi hoặc kích thước | Khi lưu lượng cao hoặc nhiều dữ liệu, bên gửi có thể chậm bao lâu? Làm sao tránh bỏ sự kiện? |
| Thời gian phản hồi/timeout | Mốc nào được đo, đã bao gồm xử lý nghiệp vụ chưa, khi quá hạn phải làm gì? |
| Lưu nhận dạng và lịch sử | Bản gửi lại muộn có còn được nhận ra không? Có đủ dữ liệu đối soát trong cửa sổ cần thiết không? |
| Tra cứu theo danh sách | Nếu có nhiều trang, lọc thời gian hoặc trạng thái thay đổi khi đọc, làm sao tránh bỏ/trùng? |
| Tương thích phiên bản | Trường mới, mã mới, trường bắt buộc hoặc nghĩa thay đổi được thông báo/áp dụng thế nào? |
| Theo dõi xử lý sau nhận | Có biết bản nào mắc ở PENDING/FAILED và ai phải hành động không? |
| Khôi phục | Sau sự cố có giữ liên kết mã và tác động trước đó không; có phải đối soát lại không? |

Không đặt một con số hiệu năng hoặc thời hạn lưu chỉ vì thường thấy ở nơi khác. Nó cần xuất phát từ nhu cầu, phạm vi và khả năng đã được người có trách nhiệm xác nhận. Nếu chưa rõ, ghi điểm mở và ảnh hưởng đến việc có thể vận hành/kiểm chứng phần nào.

### 11.1. Đọc trường mới và mã mới

Thêm một trường không bắt buộc có thể ít ảnh hưởng cấu trúc, nhưng vẫn cần hiểu quyền và nghĩa. Thêm eventType mới có thể khiến bên nhận không biết cập nhật trạng thái thế nào. Đổi nghĩa DELIVERED hoặc đơn vị tiền có thể là thay đổi nghiệp vụ lớn dù tên và kiểu trường giữ nguyên.

Hợp đồng cần cách thông báo phiên bản, thời điểm hiệu lực, giai đoạn chuyển tiếp và người xác nhận tương thích. Không lấy việc một bên “bỏ qua trường lạ” làm bằng chứng mọi thay đổi tương lai đều an toàn.

### 11.2. Danh sách tra cứu và đối soát có thể thiếu do cách đọc

Nếu nguồn kỳ vọng được lấy qua API phân trang, phải hiểu điều kiện lọc, thứ tự, thời điểm chốt và cách duyệt đủ trang. Không coi trang đầu hoặc một phép đếm hiện tại là toàn bộ dữ liệu của cửa sổ.

Trong EVT-01, danh mục kỳ vọng đã được cung cấp đầy đủ như giả định để tính. Với hệ thống thật, cần chứng minh nguồn danh mục và cách lấy không bỏ sót trước khi dùng nó làm mẫu số. Một số tổng lấy từ chính bảng đã nhận không phải nguồn độc lập để biết những sự kiện chưa từng nhận.

## 12. Ca độc lập: đọc API hoàn tiền bằng tác động tài chính

### 12.1. Dữ kiện và giả định bổ sung

Dữ kiện: đơn hàng **900.000 đồng** có hai lần hoàn **300.000 đồng** và **200.000 đồng**; yêu cầu thứ hai gửi trùng.

Để phân tích được phép tính, bổ sung các **giả định học tập**:

- RF-01 là ý định hoàn hợp lệ 300.000 đồng; RF-02 là ý định hoàn hợp lệ 200.000 đồng. Bản gửi trùng là cùng RF-02, cùng nội dung, không phải ý định thứ ba.
- Cả hai ý định thực sự hoàn tất thành công đúng một lần.
- Đơn vị là đồng Việt Nam, không có phí, đổi tiền, giao dịch hoàn hoặc điều chỉnh khác.
- Cấu trúc và mã minh họa không phải một API thanh toán thật.

Kết quả đúng:

    Tổng hoàn = 300.000 + 200.000 = 500.000 đồng
    Giá trị còn lại = 900.000 − 500.000 = 400.000 đồng

Nếu bản trùng RF-02 tạo thêm hoàn, tổng bị ghi thành **700.000 đồng**, còn lại **200.000 đồng**. Nó vẫn không vượt 900.000 đồng, nên chỉ có kiểm soát tổng không vượt giá trị đơn không đủ ngăn trùng.

Ca này độc lập với EVT-01. Mã RF-02 không thuộc cùng không gian với mã sự kiện giao hàng; số lần gọi hoàn tiền không được đưa vào mẫu số số sự kiện kỳ vọng.

### 12.2. Đọc một yêu cầu hoàn giả lập

    {
      "orderId": "ORDER-900",
      "refundIntentId": "RF-02",
      "amountVnd": 200000
    }

BA cần làm rõ orderId thuộc ai, refundIntentId nhận dạng ý định hay một lần truyền, amountVnd là giá trị nguyên theo đơn vị nào, số tiền còn được phép hoàn tính từ trạng thái nào và ai được tạo yêu cầu.

Hai yêu cầu có cùng đơn hàng và số tiền chưa tự chứng minh là trùng: có thể là hai ý định hợp lệ riêng nếu nghiệp vụ cho phép. Trong dữ kiện bài đã biết bản sau là cùng RF-02 nên không cộng thành ý định mới. Hợp đồng thực cần nói rõ cách nhận dạng đó, không chỉ dựa vào việc “trông giống nhau”.

### 12.3. Phản hồi chấp nhận chưa tự chứng minh đã chuyển tiền xong

Nếu một API chỉ xác nhận tiếp nhận yêu cầu hoàn, cần đọc trạng thái tài chính và nguồn xác nhận cuối. Không tự mang nghĩa 202/STORED của API giao hàng sang API hoàn tiền: hai hợp đồng độc lập có thể có cam kết khác nhau.

Một timeout sau khi gửi lệnh hoàn không chứng minh chưa có tác động tài chính. Tự tạo refundIntentId mới để gửi lại có thể làm mất liên kết với ý định cũ và tạo thêm hoàn.

Những điều cần hỏi gồm:

- Mã ý định có được giữ qua các lần gửi lại và phạm vi duy nhất là gì?
- Cùng mã nhưng khác tiền/nội dung trả kết quả nào?
- Nếu hai bản đến đồng thời, điều kiện không tạo thêm tác động được bảo đảm đến đâu?
- Kết quả cuối lấy từ phản hồi, tra cứu, thông báo hay đối soát nào đã thống nhất?
- Khi nội bộ và bên thanh toán khác nhau, ai điều tra và ai có quyền sửa?
- Nhận dạng/lịch sử được giữ bao lâu so với cửa sổ có thể gửi lại và đối soát?

BA làm rõ nghĩa vụ tài chính và trách nhiệm, kỹ thuật giải thích cơ chế, bên sở hữu tích hợp xác nhận năng lực thực tế. Một khóa duy nhất cục bộ hoặc một nút bị khóa không tự chứng minh toàn bộ tác động bên ngoài không lặp.

### 12.4. Không ghép quy tắc của các ca độc lập

Quy tắc số tiền nguyên dương, thiếu chứng từ trước chọn cấp và ngưỡng 20.000.000 đồng thuộc ca phiếu duyệt. Bài API hoàn có giả định amountVnd nguyên dương để mô tả dữ liệu, nhưng không suy rằng mọi khoản hoàn phải đi qua các cấp duyệt đó. Fit-Gap hai CRM và lựa chọn ba hồ sơ nhà cung cấp cũng không cung cấp thêm quy tắc API cho ca này.

Nếu đọc một API gửi phiếu duyệt trong phạm vi có quy tắc gốc, phải kiểm tra theo đúng thứ tự: tiền nguyên dương, chứng từ, rồi mới chọn cấp dưới/từ ngưỡng. Không lấy một schema có trường amount và approverTier làm bằng chứng quy tắc đã được thực thi.

## 13. Ghi câu hỏi làm rõ có thể được trả lời

Thay vì hỏi “API có chống trùng không?”, nêu một tình huống và tác động cần bảo vệ. Câu hỏi càng cụ thể càng dễ phân biệt điểm đã có căn cứ với quyết định còn thiếu.

| Câu hỏi quá rộng | Cách làm rõ tốt hơn |
|---|---|
| “Gửi thành công nghĩa là xong chưa?” | “Khi trả NEW/STORED, sự kiện đã được lưu hay trạng thái vận đơn đã cập nhật? Cách tra cứu phần còn chờ là gì?” |
| “Có chống trùng không?” | “Cùng VN-701/E3, cùng nội dung, gửi lại hoặc đồng thời thì có tạo thêm sự kiện/thông báo/tác động sau giao không? Bằng chứng nào chứng minh?” |
| “Trạng thái theo thời gian nào?” | “E3 nhận 08:31, E2 nhận 08:40 nhưng thứ tự nguồn thấp hơn; sau áp dụng, trạng thái và lịch sử được giữ thế nào?” |
| “Thiếu thì thử lại nhé?” | “E2 chưa thấy lúc 08:35 theo danh mục nguồn; bên nào tra cứu/gửi lại, giữ mã nào, theo dõi đến khi nào và ai đóng sai lệch?” |
| “Khác dữ liệu thì cập nhật?” | “Cùng cặp khóa nhưng eventType hoặc occurredAt khác, đây là đính chính hợp lệ hay xung đột? Người nào xác nhận và dấu vết nào phải giữ?” |

Một phiếu câu hỏi nên ghi mã, hợp đồng/phiên bản, dữ kiện, chỗ chưa rõ, căn cứ đã xem, ảnh hưởng, người cần trả lời và mốc cần phản hồi. Câu trả lời ghi rõ là giải thích cơ sở đã có, đề xuất thiết kế hay quyết định thay đổi đã được xác nhận.

Không tự coi im lặng, đã nhận thư hoặc người nào đó có mặt trong cuộc họp là chấp thuận hợp đồng. Các xác nhận cần đúng đối tượng, phạm vi và người có quyền.

## 14. Sổ điểm mở trước khi dùng hợp đồng để triển khai

Hợp đồng học tập 0.3 cố ý để một số phần chưa đủ như hợp đồng vận hành thực tế. Chúng cần được quản lý rõ, không bị lấp bằng giả định của người triển khai.

| Mã | Nội dung cần xác nhận | Vai trò cần tham gia | Ảnh hưởng |
|---|---|---|---|
| O1 | Chuẩn hóa/giới hạn mã, giá trị rỗng và trường bổ sung | Chủ dữ liệu, bên sở hữu API, kỹ thuật/kiểm thử | Nhận dạng và kiểm tra dữ liệu có thể khác nhau |
| O2 | Cơ chế xác thực, phạm vi vận đơn và dữ liệu được trả | Chủ quyền/kiểm soát, hai bên tích hợp | Có thể tác động hoặc lộ thông tin ngoài quyền |
| O3 | Chi tiết processingState, phát hiện lỗi sau tiếp nhận và trách nhiệm xử lý | Kỹ thuật/vận hành, chủ quy trình | Đã nhận nhưng lỗi có thể bị bỏ quên |
| O4 | Giới hạn gửi lại, thời hạn lưu nhận dạng và tra cứu | Hai bên sở hữu giao tiếp, vận hành | Bản gửi lại muộn có thể không còn được nhận ra |
| O5 | Đính chính, xung đột, hủy/hoàn hàng và loại sự kiện mới | Chủ nghiệp vụ, nguồn dữ liệu, kỹ thuật | Quy tắc đơn giản lấy sequenceNo cao nhất không đủ |
| O6 | Danh mục kỳ vọng, thời điểm chốt và cách lấy đủ dữ liệu | Nguồn gửi, dữ liệu/đối soát | Mẫu số thiếu hoặc không độc lập làm kết luận sai |
| O7 | Tải, giới hạn gọi, độ trễ, phục hồi và theo dõi | Chủ sản phẩm, kỹ thuật/vận hành, kiểm thử | Chưa đủ tiêu chí cho vận hành và nghiệm thu chất lượng |

Trong một hồ sơ thực, phải giao đầu mối chịu trách nhiệm, đầu ra, thời hạn có múi giờ và người xác nhận. Bảng vai trò là khung làm việc, chưa chứng minh các nhiệm vụ đã được tiếp nhận.

Không phải mọi điểm mở chặn mọi phân tích. Có thể kiểm tra phép đếm EVT-01 hoặc ca trùng trong phạm vi đã giả định, nhưng chưa chấp thuận toàn bộ tích hợp hoặc đưa vào sử dụng khi điều kiện thiết yếu còn thiếu. Ghi rõ phạm vi kết luận được phép.

## 15. Chuyển cách đọc hợp đồng thành tiêu chí kiểm chứng

BA và kiểm thử có thể dùng các câu hỏi đã làm rõ để xây tiêu chí, dữ liệu và bằng chứng. Không chỉ kiểm tra phản hồi có đúng cấu trúc; cần kiểm tra nghĩa và tác động.

| Mã minh họa | Tình huống | Kỳ vọng theo hợp đồng mẫu | Bằng chứng cần có |
|---|---|---|---|
| IV-01 | Sự kiện mới hợp lệ, đúng quyền | NEW/STORED chỉ sau lưu tiếp nhận bền vững; trạng thái xử lý sau đó được theo dõi riêng | Yêu cầu, phản hồi, bản tiếp nhận, trạng thái xử lý và phiên bản |
| IV-02 | Cùng VN-701/E3, cùng nội dung, gửi lại | Liên kết cùng receiptId/sự kiện; không tạo thêm tác động nghiệp vụ vì bản nhận lại | Các lần nhận, khóa duy nhất nghiệp vụ, kết quả/tác động ở các phần liên quan |
| IV-03 | Cùng cặp khóa, khác nội dung | EVENT_CONFLICT theo hợp đồng; không ghi đè hoặc tự tạo sự kiện mới | Bản trước/sau, phản hồi, dấu vết xung đột |
| IV-04 | E3 đến trước E2 | Giữ cả lịch sử; sau áp dụng thành công, E2 thấp hơn không làm lùi trạng thái trong phạm vi quy tắc mẫu | Nội dung nguồn, sequenceNo, thời điểm nhận/áp dụng, trạng thái trước/sau |
| IV-05 | Đối soát EVT-01 ở 08:35 | Ba cặp duy nhất, một bản nhận lại, thiếu VN-701/E2 so với danh mục | Danh mục độc lập, dữ liệu nhận đúng mốc, phép đếm có thể tính lại |
| IV-06 | Nguồn không có quyền với vận đơn | Không tạo/cập nhật hành trình, không trả dữ liệu vượt phạm vi cho phép | Chính sách đã xác nhận, yêu cầu/phản hồi và tác động thực |
| IV-07 | Mất phản hồi hoặc OUTCOME_UNKNOWN | Không tự kết luận chưa xử lý; dùng nhận dạng gốc và cách tra cứu/đối soát đã chốt | Dấu vết các lần truyền, trạng thái nguồn/nhận, kết quả cuối |
| IV-08 | Thiếu trường, giá trị không hợp lệ hoặc eventType ngoài tập hỗ trợ | Không được chấp nhận như một sự kiện mới hợp lệ; lỗi và trách nhiệm sửa được ghi rõ | Dữ liệu lỗi, phản hồi chi tiết theo đặc tả, kiểm tra không có tác động sai |

Các dòng trên là kế hoạch kiểm chứng, chưa phải kết quả các ca đã được chạy. Những phần còn phụ thuộc O1–O7 cần được làm rõ trước khi thực hiện/ra quyết định tương ứng; ví dụ IV-06 cần chính sách quyền cụ thể để chuẩn bị dữ liệu được phép và không được phép.

### 15.1. Một ca kiểm thử cần đủ thông tin thực hiện

Một ca gồm mã, yêu cầu/điều khoản liên kết, tiền điều kiện, dữ liệu, thao tác, kỳ vọng, cách quan sát và bằng chứng. Sau khi chạy mới bổ sung môi trường, phiên bản, thời điểm, kết quả thực tế và kết luận.

Với IV-02, chỉ gửi hai lần và thấy hai phản hồi tốt chưa đủ. Cần xem có một sự kiện nghiệp vụ đúng khóa, các lần nhận vẫn truy vết được và những tác động thuộc cam kết không xảy ra lần nữa. Nếu tác động bất đồng bộ, phải có cách biết khi nào đã xử lý và cách nhìn những tác động có thể đến muộn; không tự chọn một khoảng chờ tùy ý rồi tuyên bố không có lặp.

Với IV-04, cần giữ đầu vào có thứ tự nguồn và thời điểm nhận khác nhau. Nếu chỉ thử một chuỗi luôn đến đúng thứ tự, ca không cung cấp bằng chứng cho tình huống cần bảo vệ.

### 15.2. Kết quả phải nêu đúng loại bằng chứng

- Đọc hợp đồng phát hiện một câu mâu thuẫn hoặc thiếu cam kết là kết luận về tài liệu.
- Tính EVT-01 kiểm tra khả năng diễn giải và phép đếm trên dữ liệu mẫu.
- Chạy thử với hai bên tích hợp tạo bằng chứng về phiên bản, môi trường, dữ liệu và điều kiện đã kiểm tra.
- Đối soát vận hành cho bằng chứng trong cửa sổ và phạm vi thực tế được quan sát.

Không đổi tên các loại bằng chứng để suy rộng. Một ví dụ JSON hợp lệ không chứng minh xử lý đồng thời đúng; một ca gửi trùng đạt không chứng minh mọi bản gửi lại muộn trong mọi thời hạn đều được bảo vệ.

### 15.3. Ghi kết luận và trách nhiệm xử lý

Một sai lệch cần mã, điều khoản, tình huống, quan sát, ảnh hưởng, người xử lý, bằng chứng cần khi kiểm chứng lại và người xác nhận. Tách điều nhìn thấy khỏi giả thuyết nguyên nhân.

Nếu không có dữ liệu quan sát đủ, ghi chưa đủ bằng chứng. Nếu có phản hồi rõ mâu thuẫn hợp đồng, ghi chưa đạt trong phạm vi ca. Nếu chưa có môi trường hoặc phụ thuộc để chạy, ghi bị chặn và đầu vào cần bổ sung.

Không lấy nhiều ca đạt để bù một tác động tài chính lặp hoặc một cập nhật ngoài quyền. Người có thẩm quyền quyết định chấp nhận theo phạm vi được giao; BA và người kiểm thử không tự được miễn trừ nghĩa vụ chỉ vì đã tổng hợp kết quả.

## 16. Bài tập thực hành

Phần này chỉ nêu đề bài. Phần tự đối chiếu nằm ở mục 17. EVT-01 và ca hoàn tiền là các tình huống độc lập; không cộng số bản nhận giao hàng vào số lần hoàn hoặc số dư.

### A. Đọc một phản hồi mà không suy rộng

Với hợp đồng giao hàng 0.3, bên nhận trả:

    {
      "receiptId": "RC-701-E3",
      "trackingNumber": "VN-701",
      "eventId": "E3",
      "disposition": "NEW",
      "receiptState": "STORED",
      "processingState": "PENDING"
    }

Một người kết luận: “Đã thành công, vận đơn đã cập nhật giao thành công và lịch sử chắc chắn đủ; không cần tra cứu thêm.”

Hãy:

1. Chỉ ra những điều phản hồi thực sự bảo đảm theo hợp đồng mẫu.
2. Chỉ ra các phần kết luận chưa có bằng chứng và dữ liệu/cơ chế cần bổ sung.
3. Giải thích quan hệ giữa receiptId, eventId và trackingNumber.
4. Nếu processingState sau đó là FAILED, nêu thông tin trách nhiệm và cách xử lý cần có trong hợp đồng.
5. Viết lại câu kết luận trong tối đa ba câu, giữ đúng phạm vi.

### B. Đối soát EVT-01 ở hai thời điểm

Dùng đầy đủ dữ kiện EVT-01 tại mục 9, đặc biệt danh mục kỳ vọng gồm bốn cặp và L5 chỉ đến lúc 08:40.

1. Lúc 08:35, đếm bản nhận, sự kiện duy nhất, bản nhận lại cùng nội dung và cặp còn thiếu.
2. Tính tỷ lệ bao phủ của đúng danh mục kỳ vọng. Có thể gọi nó là tỷ lệ giao hàng thành công không?
3. Nêu hai cách đếm sai: chỉ so tổng bản nhận với tổng kỳ vọng; gộp chỉ theo eventId.
4. Sau 08:40, các số thay đổi thế nào? Có được sửa báo cáo cũ để nói 08:35 đã đủ không?
5. Theo quy tắc mẫu, sau áp dụng thành công E2 đến muộn, trạng thái VN-701 có lùi về OUT_FOR_DELIVERY không?
6. Nếu chỉ có bảng các lần nhận, chưa có processingState hoặc appliedAt, có thể khẳng định trạng thái thực thi đã cập nhật xong chưa?

### C. Xử lý bản trùng, xung đột và kết quả chưa biết

Ba tình huống dưới đây là các nhánh phân tích riêng, không cùng sửa dữ liệu EVT-01:

- C1: nhận lại VN-701/E3 với cùng nội dung DELIVERED, sequenceNo 3, occurredAt 08:30.
- C2: sau một bản E3 đã chấp nhận, nhận cùng VN-701/E3 nhưng eventType đổi thành OUT_FOR_DELIVERY; các dữ kiện khác giữ nguyên. Chưa có quyết định đính chính.
- C3: bên gửi không nhận được phản hồi sau khi gửi E3; chưa biết bên nhận đã lưu/áp dụng chưa. Có người đề xuất đổi eventId thành E4 và gửi lại cho chắc.

Hãy nêu cho từng nhánh:

1. Điều đã rõ theo hợp đồng và điều chưa biết.
2. Cách phản hồi/tác động kỳ vọng trong phạm vi mẫu.
3. Điều không được tự suy ra hoặc tự thực hiện.
4. Bằng chứng và đầu mối cần để xử lý/kiểm chứng.

Bổ sung: nếu một bản dùng eventId E3 nhưng trackingNumber VN-702, có thể bỏ nó như trùng với VN-701/E3 chỉ vì eventId giống không? Cần kiểm tra những điều gì trước khi chấp nhận nó?

### D. Đọc ca hoàn tiền độc lập

Dùng dữ kiện và giả định tại mục 12: đơn hàng 900.000 đồng; RF-01 hoàn 300.000 đồng; RF-02 hoàn 200.000 đồng; cùng RF-02 gửi trùng; hai ý định hợp lệ đều hoàn tất đúng một lần; không có điều chỉnh khác.

Người triển khai đề xuất:

> Mỗi lần gọi tạo một giao dịch mới, miễn tổng hoàn không vượt giá trị đơn. Bản trùng 200.000 đồng vẫn không vượt nên có thể nhận. Nếu timeout thì tạo mã mới để gửi lại; chỉ cần khóa nút là ngăn hết trùng.

Hãy:

1. Tính tổng hoàn/giá trị còn lại đúng và giá trị sai nếu tính thêm bản trùng.
2. Chỉ ra nghĩa vụ kết quả mà đề xuất bỏ sót.
3. Viết ít nhất bốn câu hỏi cần làm rõ trong hợp đồng, bao gồm đơn vị tiền, nhận dạng, phản hồi và trách nhiệm đối soát.
4. Phân biệt kết quả nghiệp vụ phải giữ với cơ chế thiết kế cần đánh giá.
5. Viết kết luận không tuyên bố một API thực tế đã hoạt động hoặc đã được phê duyệt.

### E. Lập danh sách câu hỏi trước bàn giao

Chọn ba điểm trong O1–O7. Với mỗi điểm, ghi:

- Một tình huống cụ thể làm lộ điểm thiếu.
- Câu hỏi cần bên có trách nhiệm trả lời.
- Phần triển khai/kiểm chứng bị ảnh hưởng.
- Đầu ra và vai trò cần xác nhận.
- Trạng thái được phép ghi khi chưa có câu trả lời.

Không tự điền một người đã nhận nhiệm vụ, thời hạn đã thống nhất hoặc quyết định đã có nếu đề không cung cấp. Có thể dùng dấu giữ chỗ rõ ràng và ghi còn chờ phân công trong hồ sơ bài tập.

## 17. Gợi ý tự đối chiếu

### A. Tiếp nhận khác với áp dụng và đủ lịch sử

Theo hợp đồng mẫu, phản hồi NEW/STORED bảo đảm sự kiện mới hợp lệ đã được lưu tiếp nhận và có mã receiptId. PENDING cho biết phần xử lý còn chờ ở thời điểm trả. Không có cơ sở kết luận hành trình đã được cập nhật, mọi tác động đã hoàn tất hoặc các sự kiện kỳ vọng khác đã có đủ.

Cần trạng thái/kết quả xử lý để biết áp dụng, và đối soát với danh mục độc lập để biết lịch sử nhận đủ. Hai việc không thay thế nhau. APPLIED của riêng E3, nếu có, vẫn không chứng minh E2 đã đến.

receiptId nhận dạng bản tiếp nhận để tra cứu; eventId là mã sự kiện trong phạm vi vận đơn; trackingNumber xác định vận đơn. Cặp trackingNumber/eventId là khóa nghiệp vụ trong hợp đồng này. Không gộp theo eventId toàn cục hoặc dùng mã một lần gọi kỹ thuật thay cho ý định nghiệp vụ.

Nếu chuyển FAILED, cần ai phát hiện, cách thông báo/tra cứu, điều kiện xử lý lại, việc giữ nhận dạng và cách xác nhận kết quả cuối. Khi hợp đồng chưa đủ, ghi điểm mở và đầu mối cần xác nhận, không tự đặt bên gửi phải gửi mới mọi lần.

Câu kết luận có thể viết:

> Sự kiện VN-701/E3 đã được lưu tiếp nhận theo hợp đồng mẫu và đang chờ xử lý. Cần theo dõi kết quả áp dụng riêng; chưa có bằng chứng từ phản hồi này rằng hành trình đã cập nhật hoặc dữ liệu kỳ vọng đã nhận đủ. Độ đầy đủ phải được đối soát theo danh mục và thời điểm chốt.

### B. Hai thời điểm của EVT-01

Ở **08:35**:

- **Bốn** bản nhận L1–L4.
- **Ba** sự kiện duy nhất theo cặp khóa: VN-701/E1, VN-702/E1, VN-701/E3.
- **Một** bản nhận lại cùng nội dung: L4.
- Thiếu theo danh mục: **VN-701/E2**.
- Bao phủ danh mục: **3/4 = 75%**.

Đó không phải tỷ lệ giao hàng thành công. VN-702/E1 và VN-701/E1 đều được đếm vì khóa gồm vận đơn; chỉ gộp eventId sẽ làm mất một sự kiện hợp lệ trong phép đếm. So tổng bốn bản nhận với bốn cặp kỳ vọng lại cho cảm giác đủ giả vì bản trùng che bản thiếu.

Sau khi L5 đến lúc **08:40**, có **năm** bản nhận, **bốn** sự kiện duy nhất, vẫn **một** bản nhận lại; danh mục đã nhận đủ trong lượt mới, bao phủ **100%**, với các giả định chất lượng đã cho. Ghi E2 nhận muộn và giữ kết quả 08:35; không sửa ngược lịch sử quan sát.

Theo quy tắc mẫu, sau áp dụng thành công E2 có sequenceNo 2 nên bổ sung lịch sử, không làm lùi trạng thái từ E3 có sequenceNo 3. Kết luận đó chỉ áp dụng phạm vi ba sự kiện không có điều chỉnh trong bài, không phải quy tắc cho mọi sự kiện giao hàng.

Bảng receivedAt không tự chứng minh đã áp dụng. Nếu chưa có processingState/appliedAt hoặc bằng chứng tác động khác theo kế hoạch, chỉ kết luận về nhận dữ liệu và kết quả kỳ vọng khi áp dụng, chưa khẳng định trạng thái thực thi đã xong.

### C. Ba nhánh ngoại lệ

**C1 — bản trùng cùng nội dung:** cùng cặp VN-701/E3 và cùng nội dung nghiệp vụ nên liên kết về bản tiếp nhận có trước, không tạo thêm tác động vì bản gửi lại. Trong mẫu trả DUPLICATE và trạng thái hiện hành của bản gốc; không mặc định APPLIED. Giữ các lần nhận cho điều tra và kiểm chứng tác động thuộc cam kết.

**C2 — xung đột cùng khóa:** cùng cặp nhưng eventType khác nên EVENT_CONFLICT, không tự ghi đè hoặc tạo sự kiện mới để bỏ qua kiểm soát. Cần dấu vết hai nội dung, đầu mối nguồn/chủ nghiệp vụ xác nhận cách đính chính và đánh giá tác động. Chưa có quyết định đính chính nên không được giả vờ bản mới đã hợp lệ.

**C3 — chưa biết kết quả:** không nhận phản hồi chưa chứng minh bên nhận chưa lưu hoặc chưa áp dụng. Không tự đổi E3 thành E4 để gửi lại; làm rõ tra cứu/đối soát và quy tắc gửi lại giữ nhận dạng theo hợp đồng. Giữ dấu vết truyền/nhận, trạng thái và kết quả cuối; không gán lỗi cho một bên cụ thể chỉ từ timeout.

VN-702/E3 không tự trùng với VN-701/E3. Cần kiểm tra phạm vi quyền, sự tồn tại/nghĩa vận đơn, cấu trúc, nội dung và các quy tắc hợp đồng của vận đơn đó. Khác khóa không có nghĩa mọi nội dung đều hợp lệ; chỉ có nghĩa không được bỏ nó vì eventId giống ở vận đơn khác.

### D. Hoàn tiền

Tổng đúng **500.000 đồng**, còn lại **400.000 đồng**. Nếu bản trùng được tính thêm, tổng sai **700.000 đồng**, còn lại **200.000 đồng**. Vì số sai vẫn thấp hơn 900.000 đồng nên kiểm soát không vượt tổng không đủ phát hiện tác động lặp.

Kết quả cần bảo vệ là cùng RF-02 không tạo thêm hoàn, RF-01 và RF-02 vẫn là hai ý định riêng hợp lệ, và trạng thái tài chính có thể đối soát. Khóa nút chỉ là một biện pháp ở tương tác; không bao phủ đường khác, gửi lại từ mạng hoặc đồng thời. Tên cơ chế cục bộ chưa chứng minh tác động ở bên thanh toán đúng một lần.

Câu hỏi phù hợp gồm:

- amountVnd là đồng Việt Nam nguyên, có giới hạn và cách kiểm tra nào? Cách tính phần còn được hoàn có xét trạng thái đang xử lý không?
- refundIntentId do ai tạo, phạm vi duy nhất/vòng đời ra sao và có giữ qua gửi lại không?
- Cùng mã nhưng khác nội dung hoặc hai bản đồng thời được phát hiện/xử lý thế nào?
- Phản hồi khẳng định đã tiếp nhận, đã chấp nhận nghiệp vụ hay đã chuyển tiền hoàn tất? Kết quả cuối tra cứu ở đâu?
- Nếu timeout hoặc trạng thái hai bên khác, ai đối soát và ai có quyền thực hiện bước tiếp theo?
- Năng lực nhận trùng/truy vấn/thông báo của bên ngoài thực sự có gì và giới hạn ra sao?

Timeout chưa chứng minh chưa hoàn; tự đổi mã có thể tạo thêm tác động. Cần thiết kế và kiểm chứng toàn luồng theo năng lực thực, không tự suy ra từ ca giao hàng rằng API hoàn tiền có cùng các mã/kênh tra cứu.

Kết luận có thể nêu phương án mô tả chưa đủ bảo vệ kết quả, và việc cộng RF-02 trái dữ kiện bản gửi trùng. Chưa có bằng chứng để nói một API thật đã tạo sai giao dịch, đáp ứng đầy đủ hoặc đã được người có quyền chấp thuận.

### E. Ví dụ một điểm mở được ghi rõ

Chọn O3 có thể viết:

> Khi đã trả STORED nhưng xử lý chuyển FAILED, hợp đồng hiện chưa đủ chi tiết ai phát hiện và điều phối xử lý lại. Cần bên sở hữu Order-App cùng vận hành/chủ quy trình xác nhận nghĩa trạng thái, cơ chế tra cứu/thông báo, trách nhiệm và điều kiện kết thúc. Phần kiểm chứng xử lý sau tiếp nhận và vận hành bị ảnh hưởng; trạng thái là cần làm rõ, chưa được coi toàn bộ luồng đã sẵn sàng. Người nhận nhiệm vụ/thời hạn cụ thể còn chờ phân công.

Với O4, tình huống có thể là bản gửi lại sau khi dữ liệu nhận dạng đã được dọn. Với O6, có thể là danh mục nguồn mới đọc một trang nhưng đã được dùng làm tổng kỳ vọng. Câu hỏi và đầu ra cần gắn đúng ảnh hưởng; không chỉ ghi “bổ sung tài liệu” mà không biết bổ sung để quyết định điều gì.

## 18. Mẫu đọc và ghi nhận hợp đồng API

Có thể dùng mẫu sau cho một thao tác hoặc một chuỗi giao tiếp có cùng mục tiêu. Các phần chưa có câu trả lời cần ghi trạng thái và người làm rõ, không thay bằng giả định đã có hiệu lực.

| Mục | Nội dung cần ghi |
|---|---|
| Mã/phiên bản hợp đồng | Tài liệu và thao tác đang được xem xét |
| Mục tiêu nghiệp vụ | Ai dựa vào kết quả gì để thực hiện công việc nào? |
| Điều kiện/quyền | Bên gọi, đối tượng, trạng thái và phạm vi được phép |
| Định danh/đơn vị | Khóa nghiệp vụ, mã lần truyền/tiếp nhận, đơn vị tiền/thời gian và chuẩn hóa |
| Dữ liệu/quy tắc | Bắt buộc, giá trị, ý nghĩa mã, điều kiện liên trường và trường hợp biên |
| Kết quả/phản hồi | Đã nhận, lưu, áp dụng hay hoàn tất tác động; nguồn xác nhận cuối |
| Ngoại lệ | Sai dữ liệu, không quyền, trùng, xung đột, chậm và kết quả chưa biết |
| Gửi lại/thứ tự | Nhận dạng ổn định, vòng đời, xử lý đến muộn/đồng thời và giới hạn |
| Đối soát | Nguồn kỳ vọng độc lập, khóa, cửa sổ, thời điểm chốt và cách lấy đủ dữ liệu |
| Trách nhiệm | Người cung cấp, điều tra, sửa, kiểm chứng và người có quyền xác nhận |
| Vận hành/thay đổi | Giới hạn, theo dõi sau nhận, phục hồi, phiên bản và thời điểm hiệu lực |
| Bằng chứng/kết luận | Ca, dữ liệu, kết quả theo phiên bản, giới hạn và điểm còn mở |

Đọc xong một hợp đồng, BA cần diễn giải được một trường hợp thành công và những ngoại lệ có ảnh hưởng bằng ngôn ngữ công việc. Người nhận phải biết dữ liệu nói về điều gì, phản hồi cho phép tin đến đâu và khi có sai lệch thì ai làm gì để xác định kết quả. Đó là cơ sở để hợp đồng trở thành thỏa thuận có thể triển khai và kiểm chứng, thay vì chỉ một danh sách trường và đường dẫn.
