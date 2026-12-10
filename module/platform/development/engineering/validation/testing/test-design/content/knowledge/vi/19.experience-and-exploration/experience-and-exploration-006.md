# Ghi lại giả thuyết, dữ liệu, quan sát và câu hỏi mới

Kiểm thử khám phá (exploratory testing) kết hợp việc học về sản phẩm, thiết kế test và thực thi test trong cùng một hoạt động. Người kiểm thử không chỉ chạy một danh sách bước đã định sẵn; họ quan sát hệ thống, hình thành giả thuyết về cách hệ thống hoạt động, thử nghiệm bằng dữ liệu phù hợp, ghi nhận điều xảy ra và dùng kết quả để đặt câu hỏi tiếp theo.

Vì hướng kiểm thử có thể thay đổi theo phát hiện mới, ghi chép là một phần của hoạt động kiểm thử. Nếu chỉ nhớ kết quả chung như “đã thử thanh toán và thấy ổn”, nhóm sẽ khó biết đã dùng dữ liệu nào, đã đi qua trạng thái nào, quan sát trực tiếp điều gì, giả định nào chưa được xác minh và có thể tái tạo vấn đề ra sao.

Một ghi chép tốt tách biệt **giả thuyết**, **dữ liệu và điều kiện thử**, **hành động**, **quan sát**, **bằng chứng** và **câu hỏi mới**. Cách ghi này giúp người khác hiểu đường suy nghĩ, lặp lại thử nghiệm, đánh giá độ tin cậy của kết luận và tiếp tục khám phá mà không phải bắt đầu từ đầu.

Sau bài học, người học có thể:

- Viết giả thuyết cụ thể, có thể kiểm tra và có điều kiện bác bỏ.
- Ghi lại môi trường, trạng thái ban đầu, dữ liệu và nguồn dữ liệu.
- Phân biệt hành động đã thực hiện với kết quả thực tế đã quan sát.
- Tách sự kiện quan sát được khỏi diễn giải hoặc suy đoán.
- Lưu bằng chứng đủ để tái tạo và điều tra mà không làm lộ dữ liệu nhạy cảm.
- Chuyển quan sát bất ngờ thành câu hỏi và thử nghiệm tiếp theo.
- Tổng hợp phiên khám phá thành phát hiện, giới hạn và đề xuất có thể truy vết.

## 1. Ghi chép giúp hoạt động khám phá có thể kiểm chứng

Kiểm thử khám phá có tính thích ứng: người kiểm thử có thể đổi hướng khi tìm thấy tín hiệu mới. Điều đó không có nghĩa hoạt động cần tùy hứng hoặc chỉ dựa vào trí nhớ. Ghi chép giúp giữ lại mối liên hệ giữa mục tiêu, dữ liệu, hành động và bằng chứng.

Một ghi chép có ích cần trả lời được các câu hỏi:

- Tôi đang cố tìm hiểu hoặc kiểm tra điều gì?
- Tôi đang dựa trên giả định nào?
- Hệ thống và dữ liệu ở trạng thái nào trước khi thử?
- Tôi đã thực hiện hành động cụ thể nào?
- Điều gì đã xảy ra và tôi quan sát nó ở đâu?
- Bằng chứng nào hỗ trợ nhận định đó?
- Điều gì vẫn chưa rõ hoặc chưa được kiểm tra?
- Phát hiện này dẫn đến câu hỏi hay thử nghiệm tiếp theo nào?

Nếu thiếu một trong các phần quan trọng, người đọc có thể nhầm giả định với sự thật, không thể tái tạo tình huống hoặc đánh giá quá mức phạm vi đã kiểm tra.

### 1.1. Ghi chép không chỉ là nhật ký thao tác

Nhật ký thao tác thường liệt kê thứ tự nhấp, nhập hoặc gọi API. Ghi chép khám phá cần thêm lý do và ý nghĩa của từng thử nghiệm.

| Nhật ký thao tác đơn thuần | Ghi chép khám phá có ích |
|---|---|
| Mở trang giỏ hàng | Kiểm tra giả thuyết giỏ hàng giữ nguyên giá sau khi mã giảm giá hết hạn |
| Nhập mã `SAVE10` | Dùng mã đã biết trạng thái, hạn sử dụng và điều kiện áp dụng |
| Nhấn Thanh toán | Ghi trạng thái đơn hàng, tổng tiền, phản hồi và thay đổi dữ liệu sau hành động |
| Trang báo lỗi | Ghi nguyên văn thông báo, mã phản hồi, thời điểm và bằng chứng liên quan |
| Thử lại lần nữa | Nêu câu hỏi mới và biến nào được thay đổi để phân biệt các nguyên nhân |

Ghi chép không cần dài dòng. Mục tiêu là lưu thông tin đủ để hiểu, đánh giá và tiếp tục công việc.

### 1.2. Gắn ghi chép với mục tiêu phiên

Một phiên khám phá nên có phạm vi và mục tiêu đủ rõ. Ví dụ:

> Khám phá cách hệ thống áp dụng, giữ và loại bỏ mã giảm giá khi giỏ hàng thay đổi trước khi thanh toán.

Mục tiêu này cho phép người kiểm thử chủ động thử nhiều đường đi, nhưng vẫn giới hạn chủ đề. Nếu trong lúc thử phát hiện vấn đề đăng nhập không liên quan, hãy ghi lại như một câu hỏi hoặc phát hiện ngoài phạm vi để xử lý sau, thay vì làm mất dấu mục tiêu ban đầu.

## 2. Viết giả thuyết có thể kiểm tra

Giả thuyết (hypothesis) là một dự đoán có căn cứ về hành vi hệ thống trong một điều kiện cụ thể. Nó giúp định hướng thử nghiệm và làm rõ điều gì sẽ được xem là bằng chứng ủng hộ hoặc bác bỏ dự đoán.

Một giả thuyết tốt thường có:

- **Đối tượng:** chức năng, dữ liệu hoặc trạng thái đang được xem xét.
- **Điều kiện:** trạng thái ban đầu và các yếu tố có liên quan.
- **Dự đoán:** hành vi dự kiến của hệ thống.
- **Cơ sở:** yêu cầu, quy tắc, tài liệu, kinh nghiệm hoặc quan sát trước đó.
- **Tiêu chí đánh giá:** bằng chứng nào sẽ hỗ trợ hoặc bác bỏ giả thuyết.

### 2.1. Ví dụ giả thuyết mơ hồ và cụ thể

| Cách viết | Đánh giá |
|---|---|
| “Mã giảm giá hoạt động đúng.” | Quá rộng; không nêu điều kiện hoặc hành vi cần quan sát |
| “Mã giảm giá có vẻ bị lỗi khi giỏ hàng thay đổi.” | Là tín hiệu ban đầu, nhưng chưa thể hiện dự đoán cụ thể |
| “Khi mã `SAVE10` còn hiệu lực và giỏ hàng đạt mức tối thiểu, giảm số lượng sản phẩm xuống dưới mức đó trước khi thanh toán thì hệ thống phải tính lại ưu đãi và tổng tiền.” | Cụ thể, có điều kiện và có kết quả để xác minh |

Giả thuyết không phải kết luận. Nếu kết quả thử không giống dự đoán, hãy ghi nhận giả thuyết bị bác bỏ hoặc cần điều chỉnh; không sửa ghi chép để làm cho dự đoán ban đầu có vẻ đúng.

### 2.2. Dùng cấu trúc “Nếu – Khi – Thì – Vì”

Một cấu trúc dễ dùng:

```text
Nếu [trạng thái/điều kiện ban đầu],
khi [hành động hoặc thay đổi dữ liệu],
thì tôi dự đoán [hành vi có thể quan sát],
vì [quy tắc, yêu cầu hoặc bằng chứng làm căn cứ].
```

Ví dụ:

```text
Nếu đơn hàng đang ở trạng thái Draft và mã giảm giá còn hiệu lực,
khi tôi thêm một sản phẩm không thuộc danh mục áp dụng,
thì hệ thống chỉ tính ưu đãi trên các sản phẩm đủ điều kiện,
vì quy tắc khuyến mại quy định sản phẩm ngoài danh mục không được giảm giá.
```

### 2.3. Xác định điều gì có thể bác bỏ giả thuyết

Giả thuyết chỉ hữu ích khi người kiểm thử biết kết quả nào sẽ làm mình thay đổi nhận định.

Ví dụ:

- Dự đoán: tổng tiền được tính lại ngay sau khi xóa sản phẩm.
- Bằng chứng ủng hộ: tổng tiền hiển thị và tổng tiền API đều thay đổi theo dữ liệu còn lại.
- Bằng chứng bác bỏ: giao diện thay đổi nhưng API vẫn trả tổng tiền cũ.
- Chưa đủ bằng chứng: giao diện hiển thị tổng mới nhưng chưa kiểm tra dữ liệu phía máy chủ.

Không nên coi thiếu bằng chứng là bằng chứng xác nhận. Nếu chưa quan sát được kết quả ở lớp cần thiết, ghi trạng thái “chưa xác minh”.

### 2.4. Phân biệt giả thuyết với câu hỏi khám phá

Giả thuyết là dự đoán cụ thể; câu hỏi khám phá mở ra một vùng cần tìm hiểu.

| Câu hỏi | Giả thuyết có thể kiểm tra |
|---|---|
| Điều gì xảy ra khi mạng bị ngắt lúc thanh toán? | Nếu kết nối mất sau khi nhà cung cấp đã nhận yêu cầu nhưng trước khi trình duyệt nhận phản hồi, hệ thống sẽ cho phép tra cứu trạng thái giao dịch trước khi gửi lại yêu cầu |
| Quyền Editor được áp dụng ở đâu? | Nếu tài khoản Viewer gọi trực tiếp API cập nhật, máy chủ sẽ từ chối dù giao diện không hiển thị nút chỉnh sửa |
| Mã giảm giá được tính thế nào? | Nếu giỏ hàng có cả sản phẩm đủ và không đủ điều kiện, chỉ phần đủ điều kiện được đưa vào cơ sở tính giảm giá |

Một câu hỏi có thể dẫn tới nhiều giả thuyết. Ghi riêng chúng giúp phân biệt điều chưa biết với điều đang dự đoán.

## 3. Ghi dữ liệu và điều kiện thử

Kết quả thử nghiệm chỉ có ý nghĩa khi biết dữ liệu và trạng thái ban đầu. Cùng một hành động có thể cho kết quả khác nhau nếu tài khoản, đơn hàng, thời gian, quyền hoặc cấu hình khác nhau.

### 3.1. Những thông tin dữ liệu cần ghi

- Định danh dữ liệu kiểm thử: mã đơn hàng, mã tài khoản giả lập, mã sản phẩm hoặc ID test.
- Giá trị quan trọng trước khi thử: số dư, tổng tiền, trạng thái, số lượng, hạn sử dụng.
- Nguồn dữ liệu: fixture, dữ liệu seed, API chuẩn bị, thao tác UI hoặc môi trường mô phỏng.
- Thời điểm tạo và thời điểm thử nếu dữ liệu phụ thuộc thời gian.
- Quy tắc hoặc giả định về dữ liệu: mã còn hiệu lực, sản phẩm đang bán, tài khoản có quyền.
- Những thay đổi đã thực hiện trước hành động chính.

Không cần sao chép toàn bộ bản ghi nếu chỉ một vài trường ảnh hưởng đến giả thuyết. Ghi các trường cần thiết để tái tạo và hiểu kết quả.

### 3.2. Ghi môi trường và cấu hình

Môi trường có thể làm thay đổi hành vi. Ghi đủ thông tin liên quan như:

| Nhóm | Thông tin có thể cần ghi |
|---|---|
| Ứng dụng | Build, commit hoặc phiên bản được kiểm thử |
| Môi trường | Local, test, staging; vùng triển khai nếu liên quan |
| Thiết bị | Hệ điều hành, thiết bị hoặc loại màn hình |
| Trình duyệt/runtime | Tên và phiên bản |
| Cấu hình | Feature flag, locale, múi giờ, thiết lập liên quan |
| Tài khoản | Vai trò, quyền, trạng thái xác thực; dùng mã định danh test an toàn |
| Phụ thuộc | Nhà cung cấp giả lập/thật, phiên bản API hoặc trạng thái dịch vụ |

Chỉ ghi yếu tố có ảnh hưởng hoặc cần thiết để tái tạo. Không đưa mật khẩu, token truy cập, khóa bí mật hoặc dữ liệu cá nhân thật vào ghi chép.

### 3.3. Phân biệt dữ liệu đầu vào và trạng thái ban đầu

Đầu vào là giá trị được gửi trong hành động; trạng thái ban đầu là tình trạng hệ thống trước khi hành động xảy ra. Ví dụ:

- Đầu vào: yêu cầu áp dụng mã `SAVE10`.
- Trạng thái ban đầu: đơn hàng Draft, có ba sản phẩm, tổng đủ điều kiện là 600.000 đồng, mã còn hiệu lực, tài khoản có quyền thanh toán.

Nếu chỉ ghi đầu vào mà bỏ trạng thái ban đầu, người khác có thể không tái tạo được vì mã giảm giá chỉ áp dụng khi giỏ hàng đạt điều kiện.

### 3.4. Ghi dữ liệu biến đổi trong phiên

Khi thử nghiệm, dữ liệu có thể thay đổi nhiều lần. Ghi lại mỗi thay đổi có liên quan:

| Thời điểm | Dữ liệu trước | Hành động thay đổi | Dữ liệu sau được xác nhận |
|---|---|---|---|
| T0 | 3 sản phẩm; tổng đủ điều kiện 600.000 | Tạo đơn hàng | Đơn Draft được tạo |
| T1 | Chưa có mã | Áp dụng `SAVE10` | Hệ thống hiển thị giảm giá 60.000 |
| T2 | Tổng đủ điều kiện 600.000 | Xóa sản phẩm 200.000 | Tổng đủ điều kiện còn 400.000 |
| T3 | Mã đang áp dụng | Mở lại phần tổng kết | Cần xác minh mã còn áp dụng hay đã bị gỡ |

Không suy ra dữ liệu sau chỉ từ thao tác. Nếu chưa đọc lại từ giao diện hoặc API, ghi “chưa xác nhận”.

## 4. Ghi hành động và trình tự thử nghiệm

Hành động (action) mô tả điều người kiểm thử thực sự làm. Hãy ghi đủ cụ thể để người khác có thể lặp lại, nhưng không cần ghi từng thao tác hiển nhiên nếu chúng không ảnh hưởng kết quả.

### 4.1. Ghi theo chuỗi có ý nghĩa

Ví dụ:

1. Tạo đơn hàng Draft với ba sản phẩm đủ điều kiện.
2. Áp dụng mã giảm giá `SAVE10`.
3. Ghi nhận tổng tiền và mức giảm hiển thị.
4. Xóa sản phẩm có giá trị 200.000 đồng.
5. Mở lại phần tổng kết đơn hàng.
6. Đọc trạng thái mã giảm giá, tổng tiền và phản hồi API tương ứng.

Trình tự này cho thấy điều kiện trước và sau khi thay đổi. Nếu đổi thứ tự, kết quả có thể khác.

### 4.2. Ghi hành động thất bại hoặc không hoàn tất

Nếu một thao tác không hoàn tất, ghi chính xác điểm dừng:

- Nút không phản hồi.
- Request không được gửi.
- Request được gửi nhưng không có response.
- API trả lỗi.
- UI báo thành công nhưng dữ liệu không thay đổi.
- Hành động hoàn tất một phần rồi bị gián đoạn.

Các trường hợp này có ý nghĩa khác nhau. Ví dụ, “không có phản hồi” không đồng nghĩa với “máy chủ không xử lý yêu cầu”; giao dịch có thể đã được xử lý nhưng phản hồi bị mất.

### 4.3. Ghi thay đổi giữa các lần thử

Khi thử lại, nêu rõ biến nào đã thay đổi. Nếu lần trước dùng Viewer và lần sau dùng Editor, hãy ghi đó là một lần thử khác với điều kiện khác. Nếu không kiểm soát thay đổi, nhóm khó biết yếu tố nào gây ra khác biệt.

Một cách ghi ngắn:

```text
Lần thử 1: Viewer, tài nguyên Standard, MFA đã xác minh.
Lần thử 2: giữ nguyên dữ liệu và tài nguyên; chỉ đổi vai trò thành Editor.
Mục đích: xác định khác biệt có đến từ vai trò hay không.
```

## 5. Ghi quan sát tách biệt với diễn giải

Đây là nguyên tắc quan trọng nhất để ghi chép đáng tin cậy.

- **Quan sát (observation):** điều có thể nhìn thấy hoặc đo được trực tiếp.
- **Diễn giải (interpretation):** ý nghĩa hoặc nguyên nhân mà người kiểm thử suy ra từ quan sát.
- **Kết luận (conclusion):** nhận định sau khi đối chiếu bằng chứng với yêu cầu và các khả năng khác.

Không gộp ba phần thành một câu như “API sai vì cache lỗi” nếu chưa có bằng chứng xác định cache là nguyên nhân.

### 5.1. Ví dụ tách quan sát và suy luận

| Loại ghi nhận | Nội dung |
|---|---|
| Quan sát | Sau khi xóa sản phẩm, UI hiển thị tổng 400.000 đồng; API đọc đơn hàng vẫn trả tổng 600.000 đồng tại thời điểm kiểm tra |
| Diễn giải | Có thể UI và API đang dùng hai nguồn dữ liệu hoặc một lớp chưa cập nhật |
| Câu hỏi | API có trả dữ liệu từ cache không? Có request cập nhật nào thất bại không? |
| Kết luận tạm thời | Có sự không nhất quán giữa UI và API trong lần thử; nguyên nhân chưa xác định |

Quan sát được giới hạn trong điều đã kiểm tra. Nếu chỉ kiểm tra một lần, không nên kết luận toàn bộ hệ thống luôn không nhất quán.

### 5.2. Dùng từ ngữ có mức độ chắc chắn phù hợp

| Mức độ | Cách ghi phù hợp |
|---|---|
| Đã quan sát trực tiếp | “Response trả mã 409”; “trạng thái đơn vẫn là Draft” |
| Đã xác minh qua nhiều nguồn | “UI, API và bản ghi test đều thể hiện tổng 400.000” |
| Có bằng chứng gợi ý | “Có dấu hiệu dữ liệu cache chưa được làm mới” |
| Chưa xác định | “Chưa rõ request cập nhật có được máy chủ xử lý hay không” |
| Giả định cần kiểm tra | “Giả thuyết: callback cũ ghi đè dữ liệu mới” |

Tránh các từ tuyệt đối như “luôn”, “không bao giờ”, “tất cả người dùng” nếu phạm vi thử nghiệm chưa đủ để chứng minh.

### 5.3. Ghi cả kết quả không có lỗi

Kết quả bình thường cũng là thông tin hữu ích nếu nó trả lời giả thuyết. Ví dụ, một yêu cầu bị từ chối đúng quy tắc có thể bác bỏ giả thuyết rằng API cho phép Viewer chỉnh sửa tài nguyên. Ghi lại điều đã kiểm tra và bằng chứng; đừng chỉ ghi các phát hiện bất thường.

## 6. Lưu bằng chứng có thể kiểm tra lại

Bằng chứng (evidence) hỗ trợ một quan sát hoặc kết luận. Nó có thể là ảnh chụp, video, log, request/response, dữ liệu sau lưu, mã giao dịch, trace ID hoặc kết quả truy vấn test.

### 6.1. Chọn bằng chứng phù hợp với nhận định

| Nhận định cần xác minh | Bằng chứng phù hợp |
|---|---|
| UI hiển thị sai tổng tiền | Ảnh hoặc video có ngữ cảnh, dữ liệu giỏ hàng và thời điểm |
| API trả dữ liệu cũ | Request/response, ID bản ghi, thời điểm và version nếu có |
| Giao dịch đã được tạo | Transaction ID và trạng thái được tra cứu từ nguồn đáng tin cậy |
| Quyền bị bỏ qua | Tài khoản/role test, request trực tiếp, response và xác minh dữ liệu không bị thay đổi |
| Callback cũ ghi đè | Correlation ID, sequence/version và thứ tự sự kiện có thể đối chiếu |

Một ảnh chụp màn hình có thể chứng minh UI hiển thị gì, nhưng không tự chứng minh dữ liệu đã được lưu trong DB. Hãy chọn nguồn bằng chứng tương ứng với điều muốn kết luận.

### 6.2. Gắn định danh và thời điểm

Khi lưu bằng chứng, ghi:

- Evidence ID.
- Thời điểm hoặc khoảng thời gian.
- Test/session ID liên quan.
- Request ID, transaction ID hoặc correlation ID nếu có.
- Phiên bản ứng dụng và môi trường.
- Mô tả ngắn điều bằng chứng thể hiện.

Không dựa vào tên file như `screenshot-final.png` mà thiếu mô tả. Tên hoặc ID nên cho phép liên kết với ghi chép và test case.

### 6.3. Bảo vệ dữ liệu nhạy cảm

Trước khi chia sẻ bằng chứng:

- Che token, cookie, mật khẩu, khóa API và thông tin xác thực.
- Dùng tài khoản và dữ liệu giả lập khi có thể.
- Ẩn thông tin cá nhân không cần thiết.
- Không chụp hoặc đính kèm toàn bộ log nếu chỉ cần một đoạn liên quan.
- Tuân thủ quyền truy cập và thời hạn lưu trữ của môi trường.

Bằng chứng cần đủ để xác minh nhưng không được tạo thêm rủi ro bảo mật hoặc quyền riêng tư.

### 6.4. Bảo toàn ngữ cảnh của ảnh và log

Một ảnh chỉ có phần thông báo lỗi có thể thiếu ngữ cảnh. Nếu phù hợp, ghi thêm URL hoặc màn hình, bước trước đó, dữ liệu liên quan và thời điểm. Với log, lưu các dòng trước và sau sự kiện cần kiểm tra, nhưng tránh làm lộ dữ liệu nhạy cảm.

## 7. Đặt câu hỏi mới từ quan sát

Khám phá có giá trị khi mỗi quan sát giúp xác định điều cần tìm hiểu tiếp. Câu hỏi mới nên xuất phát từ bằng chứng hoặc khoảng trống đã nhận ra.

### 7.1. Các nhóm câu hỏi thường dùng

- **Nguyên nhân:** Điều gì có thể giải thích quan sát này?
- **Phạm vi:** Vấn đề xuất hiện với mọi vai trò, nền tảng hay chỉ một tổ hợp?
- **Điều kiện:** Thay đổi một yếu tố có làm kết quả thay đổi không?
- **Trạng thái:** Trạng thái trước đó hoặc sau đó ảnh hưởng thế nào?
- **Dữ liệu:** Giá trị nào được lưu, chuẩn hóa hoặc tính lại?
- **Thời gian:** Vấn đề có phụ thuộc thời điểm, timeout hoặc thứ tự sự kiện không?
- **Tác động:** Có dữ liệu, giao dịch hoặc quyền nào bị ảnh hưởng không?
- **Khôi phục:** Sau lỗi, người dùng có thể tiếp tục an toàn không?

### 7.2. Chuyển câu hỏi thành thử nghiệm phân biệt

Một câu hỏi tốt dẫn đến thử nghiệm có thể phân biệt các nguyên nhân cạnh tranh.

Ví dụ, API trả tổng tiền cũ sau khi UI đã cập nhật. Hai giả thuyết:

- H1: API trả từ cache cũ.
- H2: yêu cầu cập nhật chưa được lưu thành công.

Thử nghiệm tiếp theo:

1. Ghi response của request cập nhật và ID yêu cầu.
2. Đọc lại cùng bản ghi bằng endpoint hoặc nguồn đọc độc lập được phép.
3. Nếu có, so sánh version hoặc timestamp cập nhật.
4. Đọc lại sau khi cache hết hạn hoặc bị làm mới theo cách được hỗ trợ.

Nếu request cập nhật thất bại thì H2 được hỗ trợ. Nếu bản ghi đã lưu đúng nhưng endpoint đọc vẫn trả dữ liệu cũ, H1 hoặc một vấn đề nhất quán khác cần được điều tra. Một thử nghiệm phân biệt tốt giảm số lần đoán mò.

### 7.3. Giữ danh sách câu hỏi mở

Không phải câu hỏi nào cũng cần trả lời trong phiên hiện tại. Ghi trạng thái:

- Open: chưa điều tra.
- Investigating: đang có thử nghiệm tiếp theo.
- Answered: đã có bằng chứng đủ.
- Deferred: chuyển sang phiên hoặc nhóm khác.
- Out of scope: nằm ngoài phạm vi hiện tại, kèm lý do.

Mỗi câu hỏi nên có người hoặc vai trò phụ trách nếu cần theo dõi, mức ưu tiên và liên kết tới bằng chứng liên quan.

## 8. Điều chỉnh giả thuyết trong khi khám phá

Giả thuyết có thể thay đổi khi có thông tin mới. Việc cập nhật là bình thường, nhưng cần giữ lịch sử để không làm mất lý do của các quyết định trước.

### 8.1. Không viết lại giả thuyết cũ như thể chưa từng có

Ví dụ:

```text
H1 (ban đầu): API có thể trả tổng tiền cũ do cache.
Kết quả: dữ liệu lưu trong nguồn đọc chính cũng chưa đổi.
Đánh giá: H1 chưa được hỗ trợ; cần kiểm tra request cập nhật.

H2 (mới): yêu cầu cập nhật không được chấp nhận hoặc không hoàn tất.
Thử nghiệm tiếp: kiểm tra response cập nhật, correlation ID và trạng thái giao dịch.
```

Lịch sử này cho người đọc thấy vì sao hướng khám phá thay đổi.

### 8.2. Phân biệt giả thuyết bị bác bỏ và chưa đủ dữ liệu

- **Bị bác bỏ:** có quan sát đáng tin cậy trái với dự đoán trong điều kiện đã xác định.
- **Được hỗ trợ:** quan sát phù hợp với dự đoán, nhưng chưa chắc mọi khả năng thay thế đã bị loại trừ.
- **Chưa xác định:** bằng chứng thiếu, mâu thuẫn hoặc điều kiện thử không được kiểm soát.
- **Không còn phù hợp:** phạm vi hoặc yêu cầu đã thay đổi khiến giả thuyết không còn cần thiết.

Tránh kết luận “đã chứng minh” chỉ vì một lần chạy cho kết quả như dự đoán. Mức độ chắc chắn cần tương xứng với phạm vi và chất lượng bằng chứng.

## 9. Phân biệt phát hiện, bất thường và lỗi xác nhận

Trong phiên khám phá, có thể gặp hành vi bất ngờ nhưng chưa đủ cơ sở để kết luận đó là defect.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Quan sát | Điều đã thấy hoặc đo được | API trả 409 |
| Anomaly (bất thường) | Kết quả khác dự đoán hoặc cần giải thích | Người dùng thấy thông báo “đã lưu” nhưng API trả 409 |
| Candidate issue | Bất thường có khả năng là lỗi, cần đối chiếu yêu cầu | UI báo thành công trong khi dữ liệu không thay đổi |
| Confirmed defect | Có bằng chứng đủ cho thấy hành vi vi phạm yêu cầu hoặc hợp đồng | Sau khi đối chiếu, thao tác cập nhật thành công theo UI nhưng bản ghi không đổi và yêu cầu quy định phải lưu |
| Enhancement/question | Hành vi chưa được quy định rõ hoặc đề xuất cải thiện | Thông báo lỗi khó hiểu nhưng không vi phạm tiêu chí hiện có |

Khi chưa có yêu cầu rõ, hãy ghi “cần xác nhận expected behavior” thay vì tự coi hành vi không thích là lỗi. Điều này giúp tránh báo lỗi dựa trên kỳ vọng cá nhân.

## 10. Từ ghi chép phiên khám phá đến test case có thể lặp lại

Khám phá thường bắt đầu bằng thử nghiệm linh hoạt. Khi một quy tắc hoặc lỗi đã được hiểu rõ, hãy chuyển phần có giá trị thành test case có thể chạy lại.

### 10.1. Thông tin cần chuyển thành test case

- Mục tiêu hoặc yêu cầu liên quan.
- Tiền điều kiện và trạng thái dữ liệu.
- Đầu vào và dữ liệu cụ thể.
- Các bước tái tạo.
- Kết quả mong đợi.
- Assertion cho kết quả và tác động phụ.
- Môi trường hoặc cấu hình quan trọng.
- Bằng chứng hoặc issue liên quan.

### 10.2. Ví dụ chuyển phát hiện thành test

Ghi chép khám phá ban đầu:

```text
Quan sát: Sau khi xóa sản phẩm khiến tổng đủ điều kiện thấp hơn ngưỡng,
UI vẫn hiển thị mã giảm giá như đang áp dụng.

Dữ liệu: Tổng ban đầu 600.000; sản phẩm bị xóa 200.000;
ngưỡng áp dụng 500.000; mã giảm 10%.

Câu hỏi: Tổng tiền phía máy chủ có còn tính giảm giá không?
```

Sau khi xác minh hợp đồng quy định mã phải bị gỡ khi tổng đủ điều kiện thấp hơn ngưỡng, có thể tạo test:

```text
Test ID: PROMO-RECALC-01
Tiền điều kiện: Mã còn hiệu lực; đơn Draft có tổng đủ điều kiện 600.000.
Đầu vào: Áp dụng mã 10%, sau đó xóa sản phẩm 200.000.
Bước: Đọc lại trạng thái ưu đãi và tổng tiền qua API.
Expected result: Mã không còn áp dụng; tổng tiền bằng giá trị còn lại
theo quy tắc giá; không giữ phần giảm giá cũ.
Assertion: Trạng thái promotion, discountAmount và payableAmount
đều phản ánh giỏ hàng mới.
```

Test hồi quy cần kiểm tra cả trạng thái hiển thị và dữ liệu nghiệp vụ có liên quan. Nếu chỉ kiểm tra nhãn mã giảm giá, lỗi giữ tổng tiền cũ có thể vẫn tồn tại.

## 11. Mẫu ghi chép phiên khám phá

Có thể dùng mẫu sau cho mỗi phiên. Không nhất thiết mọi trường đều dài; ghi “không áp dụng” hoặc “chưa biết” khi phù hợp.

```markdown
# Phiên khám phá: [Tên chức năng/chủ đề]

## Thông tin phiên
- Session ID:
- Người thực hiện:
- Ngày/giờ và múi giờ:
- Build/commit:
- Môi trường:
- Thiết bị/trình duyệt/runtime:
- Phạm vi:
- Ngoài phạm vi:
- Thời lượng dự kiến:

## Mục tiêu và giả thuyết
- Mục tiêu:
- H1:
- Căn cứ:
- Điều kiện có thể bác bỏ H1:

## Dữ liệu và trạng thái ban đầu
- Tài khoản/role test:
- Định danh dữ liệu:
- Trạng thái ban đầu:
- Giá trị quan trọng:
- Nguồn dữ liệu và cách chuẩn bị:
- Feature flag/cấu hình:

## Nhật ký thử nghiệm
| Thời điểm | Hành động | Dữ liệu thay đổi | Quan sát | Evidence ID |
|---|---|---|---|---|

## Phân tích
- Quan sát trực tiếp:
- Diễn giải/giả thuyết:
- Kết quả so với expected behavior:
- Giới hạn hoặc yếu tố chưa kiểm soát:

## Câu hỏi mới
- Q1:
- Q2:
- Thử nghiệm tiếp theo:

## Kết quả phiên
- Phát hiện:
- Test case cần tạo/cập nhật:
- Issue cần báo:
- Câu hỏi còn mở:
- Rủi ro chưa kiểm tra:
```

### 11.1. Mẫu ghi nhanh cho một thử nghiệm

```text
Hypothesis:
Setup/data:
Action:
Expected:
Observed:
Evidence:
Interpretation:
Next question:
```

Mẫu ngắn phù hợp khi khám phá liên tục. Với vấn đề khó tái tạo, hãy bổ sung đầy đủ phiên bản, dữ liệu, thời điểm và chuỗi sự kiện.

## 12. Ví dụ phiên khám phá hoàn chỉnh

### 12.1. Mục tiêu

Khám phá cách hệ thống xử lý thanh toán khi kết nối bị gián đoạn sau khi gửi yêu cầu thanh toán.

### 12.2. Giả thuyết ban đầu

H1: Nếu nhà cung cấp đã nhận yêu cầu thanh toán nhưng trình duyệt mất kết nối trước khi nhận phản hồi, hệ thống sẽ không tạo một giao dịch thanh toán thứ hai khi người dùng mở lại trang và thử tiếp.

Căn cứ: giao dịch có thể đã được xử lý ở nhà cung cấp dù client không nhận được response. Hành vi mong đợi cần đối chiếu với hợp đồng idempotency và quy trình tra cứu trạng thái.

### 12.3. Dữ liệu và điều kiện

| Thuộc tính | Giá trị ví dụ |
|---|---|
| Tài khoản | Tài khoản test có quyền thanh toán |
| Đơn hàng | `ORDER-TEST-042`, trạng thái Pending Payment |
| Số tiền | 250.000 đồng |
| Nhà cung cấp | Sandbox |
| Mã tham chiếu | Mã giả lập dành cho test |
| Môi trường | Staging, build đã ghi nhận |
| Mô phỏng mạng | Ngắt response phía client sau khi request được gửi |

Không dùng thông tin thanh toán thật hoặc bí mật của nhà cung cấp trong ghi chép.

### 12.4. Hành động và quan sát

| Bước | Hành động | Quan sát cần ghi |
|---|---|---|
| 1 | Mở đơn hàng Pending Payment | Trạng thái và số tiền ban đầu |
| 2 | Gửi yêu cầu thanh toán | Request ID, idempotency key và thời điểm |
| 3 | Mô phỏng mất response phía client | Client hiển thị trạng thái timeout hoặc mất kết nối |
| 4 | Tra cứu giao dịch bằng kênh được hỗ trợ | Nhà cung cấp đã nhận hay chưa; transaction ID nếu có |
| 5 | Mở lại đơn hàng | Trạng thái phía hệ thống và thông tin giao dịch |
| 6 | Thử tiếp theo quy trình giao diện | Có tạo giao dịch mới hay tái sử dụng/tra cứu giao dịch cũ |

### 12.5. Ghi nhận kết quả giả định minh họa

Giả sử quan sát cho thấy:

- Client hiển thị timeout.
- Sandbox đã tạo một giao dịch thành công với tham chiếu của đơn hàng.
- Khi mở lại trang, hệ thống hiển thị đơn vẫn Pending Payment.
- Khi người dùng thử lại, nhà cung cấp nhận một yêu cầu mới với idempotency key khác.

Quan sát này gợi ý rủi ro tạo giao dịch trùng. Tuy nhiên, cần kiểm tra trạng thái xử lý webhook, quy tắc idempotency và thời điểm cập nhật đơn hàng trước khi kết luận nguyên nhân.

### 12.6. Câu hỏi mới và thử nghiệm tiếp

- Hệ thống có nhận webhook thành công nhưng xử lý chậm không?
- Idempotency key được tạo theo đơn hàng hay theo mỗi lần nhấn?
- Nếu webhook đến trước khi client timeout, trạng thái có khác không?
- Nếu người dùng tải lại trang nhiều lần, số giao dịch có tăng không?
- Khi nhà cung cấp không nhận request ban đầu, retry có hoạt động đúng không?

Thử nghiệm tiếp theo nên phân biệt hai trường hợp: nhà cung cấp đã xử lý nhưng response bị mất; và nhà cung cấp chưa nhận request. Không gộp chúng thành một test “mạng bị lỗi”, vì expected behavior có thể khác nhau.

## 13. Tổng hợp phiên và truyền đạt kết quả

Cuối phiên, hãy tóm tắt điều đã học được và điều chưa biết. Báo cáo nên giúp người khác quyết định bước tiếp theo.

### 13.1. Cấu trúc tổng kết

- **Mục tiêu:** phạm vi đã khám phá.
- **Hoạt động:** các vùng hoặc luồng chính đã thử.
- **Phát hiện:** bất thường, lỗi đã xác nhận hoặc hành vi đáng chú ý.
- **Bằng chứng:** ID hoặc vị trí bằng chứng.
- **Giới hạn:** tổ hợp, trạng thái hoặc điều kiện chưa thử.
- **Câu hỏi mở:** điều cần làm rõ.
- **Tiếp theo:** test case hồi quy, issue, phiên khám phá mới hoặc yêu cầu cần xác nhận.

### 13.2. Không phóng đại phạm vi

Nếu chỉ thử một trình duyệt, không ghi “đã xác minh tương thích trình duyệt”. Nếu chỉ dùng một tài khoản Editor, không ghi “đã kiểm tra phân quyền”. Hãy ghi cụ thể nền tảng, vai trò, dữ liệu và đường đi đã thử.

Ví dụ:

> Đã khám phá luồng áp dụng mã giảm giá trên Chrome phiên bản X với tài khoản test Viewer và đơn Draft có ba sản phẩm. Đã thử áp dụng mã, xóa một sản phẩm và đọc lại tổng tiền qua UI/API. Phát hiện UI và API không nhất quán trong lần chạy này. Chưa thử các vai trò khác, trình duyệt khác hoặc trường hợp mã hết hạn.

### 13.3. Liên kết với backlog và truy vết

Mỗi phát hiện hoặc câu hỏi cần liên kết với một định danh có thể tra cứu: issue ID, requirement ID, test ID, session ID hoặc evidence ID. Nếu một phát hiện tạo test hồi quy, ghi quan hệ giữa test mới và bằng chứng khám phá ban đầu.

## 14. Những sai lầm thường gặp khi ghi chép

**Chỉ ghi kết luận.** “Thanh toán bị lỗi” không cho biết dữ liệu, trạng thái, hành động hoặc bằng chứng. Hãy ghi các sự kiện trước khi diễn giải.

**Viết giả thuyết như sự thật.** “Cache trả dữ liệu cũ” có thể mới chỉ là suy đoán. Ghi “giả thuyết: cache chưa được làm mới” cho đến khi có bằng chứng.

**Không ghi dữ liệu ban đầu.** Thiếu trạng thái và giá trị trước hành động khiến người khác không thể tái tạo.

**Thay đổi nhiều yếu tố cùng lúc.** Khi kết quả đổi, không biết yếu tố nào gây ra. Hãy ghi các yếu tố được giữ nguyên và yếu tố được thay đổi.

**Ghi hành động nhưng không ghi quan sát.** “Đã nhấn Lưu” không chứng minh dữ liệu đã lưu. Hãy đọc lại trạng thái hoặc dữ liệu qua nguồn phù hợp.

**Chụp ảnh nhưng thiếu ngữ cảnh.** Bằng chứng không có thời điểm, dữ liệu hoặc bước trước đó có thể khó sử dụng.

**Không ghi kết quả bình thường.** Một thử nghiệm không tìm thấy lỗi vẫn có thể xác minh giả thuyết hoặc thu hẹp phạm vi.

**Không cập nhật câu hỏi.** Nếu phát hiện mới không dẫn đến câu hỏi hoặc thử nghiệm tiếp, phiên khám phá dễ lặp lại những thao tác không tạo thêm hiểu biết.

**Ghi quá nhiều chi tiết không liên quan.** Nhật ký dài nhưng không chỉ ra giả thuyết, kết quả và bằng chứng sẽ khó đọc. Ưu tiên dữ liệu có ý nghĩa với mục tiêu.

**Đưa bí mật vào ghi chép.** Token, mật khẩu và dữ liệu cá nhân thật có thể bị phát tán khi chia sẻ báo cáo. Dùng dữ liệu test và che thông tin nhạy cảm.

## 15. Checklist ghi chép khám phá

Trước và trong phiên:

- Mục tiêu và phạm vi phiên đã rõ chưa?
- Giả thuyết có điều kiện và kết quả có thể quan sát chưa?
- Căn cứ của giả thuyết có được ghi không?
- Môi trường, build, cấu hình và tài khoản test có đủ để tái tạo không?
- Dữ liệu ban đầu và nguồn dữ liệu đã được ghi chưa?
- Hành động có thứ tự và đủ cụ thể không?
- Quan sát có tách khỏi diễn giải không?
- Bằng chứng có ID, thời điểm và ngữ cảnh không?
- Thông tin nhạy cảm đã được loại bỏ hoặc che chưa?
- Yếu tố thay đổi giữa các lần thử có được nêu rõ không?
- Câu hỏi mới có xuất phát từ quan sát hoặc khoảng trống cụ thể không?

Cuối phiên:

- Giả thuyết được hỗ trợ, bác bỏ hay chưa xác định?
- Phát hiện nào đã được đối chiếu với yêu cầu?
- Có candidate issue hoặc test hồi quy cần tạo không?
- Điều gì chưa được kiểm tra và có rủi ro gì?
- Bằng chứng, test ID, requirement ID và issue ID có liên kết không?
- Người tiếp nhận có thể hiểu và tiếp tục khám phá từ ghi chép không?

## 16. Tự kiểm tra kiến thức

1. Một giả thuyết khác câu hỏi khám phá ở điểm nào?
2. Vì sao cần ghi trạng thái ban đầu ngoài dữ liệu đầu vào?
3. Sau khi xóa sản phẩm, UI hiển thị tổng mới nhưng API trả tổng cũ. Điều gì là quan sát và điều gì chỉ là giả thuyết?
4. Một ảnh chụp màn hình hiển thị “Thanh toán thành công” có đủ chứng minh nhà cung cấp đã ghi nhận giao dịch không? Cần bằng chứng nào khác?
5. Nếu thử lại và thay cả vai trò, dữ liệu lẫn trình duyệt, vì sao khó xác định nguyên nhân khác biệt?
6. Khi nào nên chuyển ghi chép khám phá thành test case hồi quy?
7. Vì sao cần giữ lịch sử giả thuyết đã bị bác bỏ?

**Gợi ý trả lời:**

1. Câu hỏi nêu điều cần tìm hiểu; giả thuyết đưa ra dự đoán cụ thể trong điều kiện xác định và có thể được hỗ trợ hoặc bác bỏ bằng thử nghiệm.
2. Vì cùng đầu vào có thể cho kết quả khác theo trạng thái tài khoản, đơn hàng, quyền, cấu hình hoặc dữ liệu tham chiếu trước hành động.
3. Quan sát là UI hiển thị tổng mới và API trả tổng cũ tại thời điểm kiểm tra. Cache cũ hoặc request cập nhật thất bại chỉ là các giả thuyết cần kiểm tra.
4. Chưa đủ. Cần transaction ID hoặc tra cứu trạng thái từ nguồn có thẩm quyền, cùng correlation/request ID nếu có.
5. Vì nhiều biến thay đổi cùng lúc; không thể cô lập yếu tố gây ra kết quả khác. Nên giữ các yếu tố khác cố định và thay một yếu tố có chủ đích.
6. Khi hành vi, tiền điều kiện, dữ liệu, expected result và cách tái tạo đã đủ rõ; đặc biệt khi phát hiện lỗi hoặc quy tắc có rủi ro cần bảo vệ hồi quy.
7. Để người khác hiểu quá trình suy luận, biết khả năng nào đã được loại trừ và không lặp lại thử nghiệm không cần thiết.

## 17. Ghi nhớ khi ghi chép khám phá

- Giả thuyết là dự đoán có thể kiểm tra; câu hỏi là điều cần tìm hiểu.
- Ghi rõ dữ liệu, trạng thái ban đầu, môi trường và nguồn dữ liệu.
- Ghi hành động đã thực hiện, không suy ra kết quả chỉ từ thao tác.
- Tách quan sát trực tiếp khỏi diễn giải và kết luận.
- Bằng chứng phải phù hợp với nhận định, có định danh và đủ ngữ cảnh để tái tạo.
- Ghi câu hỏi mới và thử nghiệm phân biệt để dẫn dắt bước khám phá tiếp theo.
- Giữ lịch sử giả thuyết được hỗ trợ, bác bỏ hoặc chưa xác định.
- Chuyển phát hiện đã hiểu rõ thành test case có expected result, assertion và truy vết.
- Không phóng đại phạm vi và không đưa bí mật hoặc dữ liệu nhạy cảm vào ghi chép.
