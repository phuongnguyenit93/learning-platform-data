# Điều hướng giao diện, tìm kiếm chung và bộ chọn thời gian

Một truy vấn đúng vẫn có thể cho kết quả sai kỳ vọng nếu bạn đang ở nhầm organization, dùng nhầm ô tìm kiếm hoặc chọn sai khoảng thời gian. Vì vậy, sử dụng Datadog hiệu quả bắt đầu từ việc định hướng được giao diện và hiểu phạm vi của từng thao tác.

Bài học này hướng dẫn cách tìm đúng khu vực làm việc, phân biệt tìm kiếm chung với truy vấn telemetry, và sử dụng bộ chọn thời gian khi điều tra metrics, logs và APM traces. Vị trí hoặc nhãn của một số điều khiển có thể thay đổi theo giao diện, quyền và sản phẩm được sử dụng; hãy nhận diện theo chức năng thay vì ghi nhớ tọa độ nút bấm.

## 1. Ba câu hỏi trước khi thao tác

Trước khi kết luận “Datadog không có dữ liệu”, hãy xác nhận:

1. **Tôi đang làm việc trong phạm vi nào?** Site, organization và quyền của tài khoản.
2. **Tôi đang tìm loại đối tượng nào?** Trang chức năng, dashboard, monitor, log, trace hay metric.
3. **Tôi đang xem thời điểm nào?** Khoảng thời gian, múi giờ và trạng thái cập nhật.

Ba câu hỏi này giúp tránh việc sửa cấu hình thu thập khi vấn đề thực chất nằm ở phạm vi xem.

Ví dụ, một người gõ tên dịch vụ vào tìm kiếm chung và không thấy dòng log. Điều đó chưa chứng minh logs của dịch vụ bị mất. Người đó có thể cần mở khu vực tìm logs và truy vấn trong đúng khoảng thời gian.

## 2. Nhận diện các vùng chức năng trên giao diện

Có thể xem giao diện theo bốn vùng trách nhiệm:

| Vùng chức năng | Dùng để làm gì? | Cần chú ý |
|---|---|---|
| Điều hướng sản phẩm và trang | Mở khu vực hạ tầng, APM, logs, dashboard hoặc monitor | Mục xuất hiện phụ thuộc quyền và khả năng được sử dụng |
| Phạm vi tài khoản và tổ chức | Xác nhận organization, người dùng và thiết lập liên quan | Chuyển organization thay đổi phạm vi làm việc |
| Tìm kiếm hoặc truy vấn | Tìm tài nguyên hoặc chọn dữ liệu cần phân tích | Ô tìm kiếm chung khác ô truy vấn của một explorer |
| Thời gian và cách trình bày | Chọn khoảng thời gian, cập nhật và mức tổng hợp | Có thể có điều khiển cấp trang hoặc cấp thành phần |

Không phải trang nào cũng có đủ bốn vùng. Một trang danh sách tài nguyên khác với một explorer dữ liệu; một trang cấu hình monitor cũng khác với biểu đồ lịch sử của monitor.

### 2.1. Chọn trang theo câu hỏi

| Câu hỏi hiện tại | Điểm bắt đầu phù hợp |
|---|---|
| Dịch vụ nào đang bị chậm? | Khu vực APM hoặc dashboard dịch vụ |
| Máy hoặc node nào thiếu tài nguyên? | Khu vực hạ tầng hoặc dashboard tài nguyên |
| Một thông báo lỗi xuất hiện ở đâu? | Logs Explorer hoặc khu vực tìm logs |
| Những bước nào tạo nên một yêu cầu chậm? | Khu vực tìm và xem traces |
| Cảnh báo nào đang hoạt động? | Danh sách và trang chi tiết monitor |
| Cần một góc nhìn tổng hợp cho ca trực | Dashboard được thiết kế cho mục tiêu đó |

Không có một trang duy nhất phù hợp cho mọi câu hỏi. Khi mục tiêu thay đổi, nên chuyển sang loại dữ liệu có khả năng trả lời trực tiếp.

### 2.2. Điều hướng bằng danh tính đối tượng

Khi đã biết tên dịch vụ, dashboard hoặc monitor, có thể sử dụng tìm kiếm chung để đi đến tài nguyên được hỗ trợ. Khi đã mở đúng khu vực, tiếp tục dùng bộ lọc và truy vấn ở đó.

Cách làm này tách hai việc:

- Tìm nơi làm việc.
- Tìm dữ liệu bên trong nơi đó.

## 3. Tìm kiếm chung và truy vấn dữ liệu

### 3.1. Tìm kiếm chung là công cụ điều hướng

Tìm kiếm chung giúp tìm các trang chức năng và những tài nguyên mà chức năng đó hỗ trợ tìm, trong phạm vi người dùng có quyền truy cập.

Ví dụ, bạn có thể muốn mở một dashboard đã biết tên hoặc đi đến một khu vực phân tích mà không duyệt toàn bộ menu.

Không nên mặc định rằng tìm kiếm chung là một truy vấn hợp nhất trên mọi dòng log, mọi span và mọi điểm metric. Một từ không xuất hiện trong kết quả điều hướng chưa cho biết nó có tồn tại trong telemetry hay không.

### 3.2. Explorer là nơi truy vấn loại dữ liệu cụ thể

Một explorer làm việc với một loại dữ liệu cùng các thuộc tính và thao tác phù hợp.

| Nơi tìm | Đối tượng chính | Ví dụ mục tiêu |
|---|---|---|
| Tìm kiếm chung | Trang hoặc tài nguyên được hỗ trợ | Mở dashboard của nhóm |
| Logs Explorer | Sự kiện logs trong phạm vi tìm | Tìm lỗi của learning-api |
| Khu vực tìm traces | Traces hoặc spans có thể tìm theo cấu hình | Tìm yêu cầu có độ trễ cao |
| Công cụ khám phá metrics | Chuỗi metrics và phép tổng hợp | Xem CPU theo host |
| Danh sách monitor | Cấu hình và trạng thái monitor | Tìm monitor của dịch vụ |

Cú pháp và ý nghĩa thuộc tính có thể khác nhau giữa các loại dữ liệu. Không sao chép một truy vấn từ logs sang metrics rồi giả định nó có cùng nghĩa.

### 3.3. Ví dụ truy vấn logs

Trong một nguồn logs đã được gắn tag nhất quán, truy vấn sau minh họa việc thu hẹp phạm vi:

```text
service:learning-api env:production
```

Nếu cần tìm logs có trạng thái lỗi và dữ liệu được phân loại trạng thái phù hợp, có thể bổ sung:

```text
service:learning-api env:production status:error
```

Truy vấn chỉ có ích khi nguồn dữ liệu thực sự mang các thuộc tính mong đợi. Nếu log bị gắn sai tên dịch vụ hoặc môi trường, một truy vấn đúng cú pháp vẫn có thể không tìm thấy nó.

Đây là ví dụ dành cho tìm logs. Một truy vấn metrics còn cần tên metric và phép tổng hợp phù hợp; không chỉ là một chuỗi bộ lọc.

### 3.4. Tìm từ rộng đến hẹp

Một quy trình thực dụng:

1. Chọn loại dữ liệu.
2. Chọn khoảng thời gian đủ bao quát.
3. Lọc môi trường.
4. Lọc dịch vụ.
5. Bổ sung điều kiện về lỗi, phiên bản hoặc tài nguyên.
6. Mở một kết quả cụ thể để xem ngữ cảnh.

Thêm mọi điều kiện ngay từ đầu có thể làm khó việc nhận ra điều kiện nào đang loại hết dữ liệu.

Nếu không có kết quả, giảm một điều kiện có chủ đích rồi quan sát thay đổi. Không xóa toàn bộ bộ lọc và kết luận từ một tập dữ liệu hoàn toàn khác mà không ghi nhận sự thay đổi phạm vi.

## 4. Bộ chọn thời gian quyết định bằng chứng bạn thấy

Telemetry có dấu thời gian. Truy vấn cần một khoảng để xác định dữ liệu nào được xem xét.

Giả sử sự cố xảy ra lúc 09:10 nhưng bạn mở trang lúc 10:00 với phạm vi “15 phút gần nhất”. Khoảng xem chỉ bao gồm phần sau sự cố. Biểu đồ bình thường trong khoảng đó chưa chứng minh sự cố không tồn tại.

Cần chọn thời gian dựa trên câu hỏi:

- Theo dõi tình trạng hiện tại: khoảng tương đối gần hiện tại.
- Điều tra sự cố đã xảy ra: khoảng tuyệt đối bao quanh sự cố.
- So sánh trước và sau thay đổi: khoảng đủ để nhìn cả hai phía của mốc thay đổi.
- Xem xu hướng: khoảng dài phù hợp, kèm hiểu biết về mức tổng hợp.

## 5. Khoảng tương đối và khoảng tuyệt đối

### 5.1. Khoảng tương đối

Khoảng tương đối mô tả thời gian theo hiện tại, chẳng hạn “30 phút gần nhất”.

Khi trang cập nhật theo thời gian hiện tại, phạm vi này dịch chuyển. Hai người mở cùng một lựa chọn tương đối cách nhau một giờ có thể nhìn hai tập dữ liệu khác nhau.

Khoảng tương đối phù hợp với:

- Ca trực theo dõi hoạt động mới.
- Kiểm chứng dữ liệu vừa được gửi.
- Quan sát diễn biến trong khi đang khắc phục.
- Phát hiện hệ thống đã trở về trạng thái ổn định chưa.

### 5.2. Khoảng tuyệt đối

Khoảng tuyệt đối có thời điểm bắt đầu và kết thúc cụ thể.

Ví dụ:

```text
Bắt đầu: 2026-11-29 09:00:00 UTC+07:00
Kết thúc: 2026-11-29 09:20:00 UTC+07:00
```

Khoảng này phù hợp khi phối hợp điều tra và viết báo cáo. Người đọc có thể tái hiện cùng phạm vi thay vì phải suy ra “30 phút gần nhất” được tính tại thời điểm nào.

### 5.3. Chọn đúng cho từng giai đoạn

Một hành trình điều tra thường dùng cả hai:

1. Bắt đầu bằng khoảng tương đối để nhận ra vấn đề đang xảy ra.
2. Chuyển sang khoảng tuyệt đối khi đã xác định mốc sự cố.
3. Mở rộng để có dữ liệu trước sự cố làm đối chiếu.
4. Sau khắc phục, dùng khoảng gần hiện tại để kiểm tra diễn biến mới.

Khi chuyển giai đoạn, cần để ý trang đang cập nhật theo hiện tại hay đang giữ một khoảng lịch sử.

## 6. Múi giờ và cách ghi mốc thời gian

### 6.1. Cùng một thời điểm có nhiều cách hiển thị

09:10 tại UTC+07:00 tương ứng 02:10 UTC trong cùng ngày.

Ví dụ khoảng điều tra:

| Cách hiển thị | Bắt đầu | Kết thúc |
|---|---|---|
| UTC+07:00 | 2026-11-29 09:00 | 2026-11-29 09:20 |
| UTC | 2026-11-29 02:00 | 2026-11-29 02:20 |

Hai dòng mô tả cùng một khoảng thực tế. Nếu một người nhập 09:00 dưới múi giờ UTC, người đó đã chọn một thời điểm khác.

### 6.2. Ngày cũng có thể thay đổi

00:15 ngày 29/11 ở UTC+07:00 tương ứng 17:15 ngày 28/11 UTC. Vì thế, tìm theo ngày mà không ghi múi giờ dễ gây lệch cả ngày điều tra.

Khi trao đổi một mốc quan trọng, nên ghi ngày, giờ và độ lệch múi giờ hoặc dùng dạng thời gian có thông tin múi giờ rõ ràng.

Ví dụ:

```text
2026-11-29T09:10:00+07:00
2026-11-29T02:10:00Z
```

Hai cách trên mô tả cùng một thời điểm.

### 6.3. Kiểm tra cách giao diện hiển thị

Không nên suy ra múi giờ của giao diện chỉ từ vị trí địa lý của người dùng. Hãy kiểm tra thiết lập hoặc chỉ báo thời gian đang được dùng trên trang.

Cũng cần phân biệt dấu thời gian trong nội dung log với dấu thời gian mà hệ thống dùng để sắp xếp và tìm sự kiện. Một thông điệp có thể chứa nhiều mốc thời gian phục vụ những mục đích khác nhau.

## 7. Thời gian sự kiện và thời gian dữ liệu đến

Một log có thể được tạo lúc 09:10 nhưng đến hệ thống phân tích muộn hơn do bộ đệm, mạng hoặc tuyến chuyển tiếp. Dấu thời gian được dùng để truy vấn phụ thuộc cách nguồn và pipeline xử lý thời gian của sự kiện.

Nếu đang tìm dữ liệu mới mà không thấy, cần xem xét:

- Nguồn có phát đúng thời gian không?
- Đồng hồ của nguồn có hợp lý không?
- Có độ trễ trên đường thu thập không?
- Trường thời gian có được phân tích đúng không?
- Khoảng truy vấn đang bao quát thời điểm liên quan chưa?

Không nên chỉ kéo phạm vi thời gian rộng ra vô hạn. Mở rộng là một thao tác chẩn đoán; nếu nguồn ghi thời gian sai, cần xác định và sửa nguyên nhân.

Tương tự, khi dữ liệu xuất hiện muộn trong một khoảng lịch sử, biểu đồ của khoảng đó có thể thay đổi sau lần đầu bạn xem. Cần ghi nhận thời điểm truy vấn và trạng thái dữ liệu khi điều tra những trường hợp có độ trễ thu thập.

## 8. Cấp trang, cấp widget và cửa sổ đánh giá

Các khái niệm thời gian sau có thể cùng xuất hiện nhưng có ý nghĩa khác nhau.

| Khái niệm | Ý nghĩa |
|---|---|
| Khoảng thời gian của trang | Phạm vi dữ liệu được trang dùng cho các thành phần tuân theo nó |
| Khoảng hoặc tùy chọn riêng của widget | Một thành phần có thể có cách xem thời gian riêng theo cấu hình |
| Độ chia thời gian của biểu đồ | Dữ liệu được nhóm theo những khoảng nhỏ để trình bày |
| Cửa sổ đánh giá của monitor | Khoảng dữ liệu được dùng khi đánh giá điều kiện cảnh báo |
| Khoảng so sánh | Một phạm vi khác được đặt cạnh phạm vi chính để đối chiếu |

### 8.1. Đổi khoảng xem không tự sửa monitor

Nếu bạn mở lịch sử monitor trong một giờ, điều đó không có nghĩa monitor chuyển sang đánh giá trên một giờ. Cửa sổ đánh giá nằm trong cấu hình của monitor.

Khoảng xem giúp đọc bằng chứng; cấu hình đánh giá quyết định cách trạng thái được tính.

### 8.2. Không mặc định mọi widget giống nhau

Khi hai widget cho kết quả khác kỳ vọng, kiểm tra truy vấn, bộ lọc, thời gian riêng và phép tổng hợp. Một số thành phần có thể được thiết kế để hiển thị trạng thái hiện tại hoặc một phạm vi riêng.

Không kết luận một widget bị lỗi chỉ vì nó không thay đổi theo cách bạn dự đoán khi đổi thời gian cấp trang.

### 8.3. Phạm vi dài có thể che đỉnh ngắn

Một đợt lỗi kéo dài một phút có thể rất rõ khi xem 15 phút, nhưng khó nhìn hơn trên biểu đồ nhiều ngày với mức tổng hợp lớn.

Khi điều tra:

1. Dùng phạm vi rộng để định vị.
2. Thu hẹp quanh mốc bất thường.
3. Kiểm tra đơn vị và phép tổng hợp.
4. Đối chiếu với logs hoặc traces của cùng khoảng.

Không dùng một biểu đồ dài hạn đã tổng hợp mạnh để bác bỏ một phản ánh ngắn hạn của người dùng.

## 9. Tự động cập nhật và giữ ảnh chụp điều tra

Trang đang theo hiện tại có thể thay đổi trong khi bạn phân tích. Điều đó hữu ích cho theo dõi trực tiếp nhưng có thể làm mất mốc đang điều tra khỏi cửa sổ.

Khi cần tái hiện:

- Chọn khoảng tuyệt đối.
- Ghi các bộ lọc đang dùng.
- Xác nhận trang không còn dịch chuyển theo hiện tại ngoài ý muốn.
- Nếu dùng liên kết chia sẻ, mở lại để kiểm tra thời gian và bộ lọc được giữ đúng.
- Ghi riêng thông tin quan trọng nếu liên kết không giữ đủ phạm vi.

Một liên kết không tự cấp quyền cho người nhận. Người nhận vẫn cần quyền vào đúng organization và dữ liệu.

Ảnh chụp màn hình giúp ghi nhận một trạng thái hiển thị, nhưng thường không đủ để tái hiện truy vấn. Nếu ảnh dùng cho báo cáo, nên kèm tên dữ liệu, phạm vi thời gian, múi giờ và bộ lọc chính.

## 10. Một quy trình điều hướng khi có sự cố

Giả sử nhóm nhận phản ánh: “Đăng ký khóa học chậm từ khoảng 09:10”.

### Bước 1: Xác nhận phạm vi tài khoản

Mở đúng site và organization. Kiểm tra quyền đủ để xem dữ liệu cần thiết. Không bắt đầu bằng việc tìm tên dịch vụ trong một organization khác.

### Bước 2: Đặt khoảng điều tra

Chọn 09:00–09:20 với múi giờ rõ ràng. Khoảng này có dữ liệu trước và sau mốc phản ánh.

Nếu thời gian được người báo cung cấp chưa rõ múi giờ, ghi nhận giả định và đối chiếu bằng các mốc đã biết như sự kiện triển khai hoặc thời điểm thử có kiểm soát.

### Bước 3: Mở góc nhìn dịch vụ

Dùng điều hướng hoặc tìm kiếm chung để đến khu vực APM hay dashboard phù hợp. Chọn `learning-api` và production.

Kiểm tra độ trễ, lỗi và lưu lượng. Ghi nhận thời điểm bất thường thay vì chỉ ghi một con số tổng.

### Bước 4: Chuyển sang traces

Tìm những yêu cầu chậm trong cùng phạm vi. Mở một trace để xác định bước chiếm thời gian.

Khi chuyển trang, xác nhận lại khoảng thời gian và bộ lọc; không mặc định mọi điều kiện đều được truyền theo.

### Bước 5: Chuyển sang logs

Tìm logs liên quan đến dịch vụ, thời gian và ngữ cảnh trace nếu có. Một truy vấn quá hẹp có thể bỏ sót log của bước phụ thuộc hoặc log được ghi ngoài ngữ cảnh yêu cầu.

Mở rộng có chủ đích khi cần, đồng thời ghi rõ phạm vi đã thay đổi.

### Bước 6: Đối chiếu hạ tầng

Xem tài nguyên liên quan trong cùng khoảng. Kiểm tra liệu thời điểm độ trễ tăng có đi cùng thay đổi tài nguyên hay sự kiện hạ tầng.

Sự trùng thời điểm là đầu mối; cần thêm bằng chứng trước khi kết luận nguyên nhân.

### Bước 7: Chia sẻ phạm vi tái hiện

Gửi thông tin đủ để người khác tái hiện:

```text
Organization: phạm vi được giao
Dịch vụ: learning-api
Môi trường: production
Khoảng: 2026-11-29 09:00–09:20 UTC+07:00
Dấu hiệu: độ trễ tăng quanh 09:10
Dữ liệu đã xem: metrics, trace liên quan, logs tương ứng
```

Không đưa bí mật hoặc dữ liệu nhạy cảm không cần thiết vào mô tả chia sẻ.

## 11. Các lỗi thao tác thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra | Cách xử lý |
|---|---|---|
| Không thấy trang hoặc tài nguyên | Sai organization, thiếu quyền hoặc tìm sai loại đối tượng | Xác nhận phạm vi và dùng điều hướng phù hợp |
| Tìm tên lỗi trong tìm kiếm chung không ra log | Dùng công cụ điều hướng thay cho explorer | Mở khu vực logs rồi truy vấn |
| Biểu đồ bình thường dù vừa có sự cố | Khoảng xem không bao quanh sự cố | Chuyển sang khoảng tuyệt đối |
| Đồng nghiệp nhìn thấy một đỉnh khác | Khác múi giờ, thời gian hoặc bộ lọc | Ghi rõ thời điểm và đối chiếu phạm vi |
| Một widget không khớp widget khác | Khác truy vấn, phép tổng hợp hoặc thời gian riêng | Kiểm tra cấu hình từng thành phần |
| Dữ liệu lúc có lúc không khi đang xem | Cửa sổ tương đối đang dịch chuyển hoặc có độ trễ dữ liệu | Giữ khoảng phù hợp và kiểm tra tuyến thu thập |
| Không thấy log mới nhưng thấy log cũ | Nguồn mới chưa đến, sai thời gian hoặc lọc sai | Kiểm tra phát dữ liệu, timestamp và bộ lọc |
| Monitor cảnh báo nhưng biểu đồ đang thấp | Khác thời điểm xem hoặc cách đánh giá | Xem lịch sử và cấu hình cửa sổ monitor |

Mục tiêu là xác định khác biệt cụ thể, không thử ngẫu nhiên nhiều điều khiển rồi mất dấu phạm vi ban đầu.

## 12. Bài tập thao tác có kiểm chứng

### Bối cảnh

Bạn được cấp một môi trường thực hành có dịch vụ `learning-api`, một dashboard, logs và traces. Chỉ sử dụng tài nguyên được giao.

### Yêu cầu 1: Phân biệt hai loại tìm kiếm

Dùng tìm kiếm chung để mở dashboard đã biết tên. Sau đó mở Logs Explorer và tìm logs của dịch vụ trong môi trường thực hành.

Ghi lại:

- Đối tượng tìm ở mỗi nơi.
- Bộ lọc nào được dùng.
- Vì sao hai thao tác không thay thế nhau.

### Yêu cầu 2: Kiểm tra khoảng tương đối

Chọn một khoảng gần hiện tại. Ghi thời điểm bắt đầu và kết thúc mà nó đang bao quát. Sau khi trang cập nhật, quan sát phạm vi có dịch chuyển không.

Mục tiêu là nhận ra dữ liệu có thể thay đổi dù bạn không sửa truy vấn.

### Yêu cầu 3: Chuyển sang khoảng tuyệt đối

Chọn một khoảng cố định có hoạt động thử đã biết. Ghi ngày, giờ và múi giờ.

Mở lại phạm vi đó bằng thao tác hoặc liên kết phù hợp, rồi xác nhận không vô tình quay về “gần hiện tại”.

### Yêu cầu 4: Đối chiếu ba tín hiệu

Xem metrics, logs và traces trong cùng phạm vi. Với mỗi lần chuyển trang, xác nhận:

1. Organization.
2. Dịch vụ và môi trường.
3. Thời gian.
4. Múi giờ.
5. Bộ lọc bổ sung.

Nếu thiếu một loại tín hiệu, ghi bằng chứng về phạm vi đã kiểm tra trước khi kết luận đường thu thập có lỗi.

### Yêu cầu 5: Tạo một ghi chú tái hiện

Viết một ghi chú ngắn có khoảng thời gian tuyệt đối, truy vấn hoặc bộ lọc, tên tài nguyên và dấu hiệu quan sát. Nhờ một người có quyền phù hợp hoặc dùng phiên kiểm chứng được phép để xác nhận có thể mở lại đúng phạm vi.

Không dùng thao tác thay đổi monitor hoặc cấu hình thu thập để hoàn thành bài tập điều hướng.

## 13. Tự kiểm tra kiến thức

1. Tìm kiếm chung khác Logs Explorer ở mục tiêu nào?
2. Vì sao không thấy kết quả tìm kiếm chưa đủ để kết luận không có dữ liệu?
3. Khi nào nên dùng khoảng tương đối, khi nào nên dùng khoảng tuyệt đối?
4. 09:10 UTC+07:00 tương ứng thời điểm nào ở UTC?
5. Vì sao một mốc gần nửa đêm cần ghi cả ngày và múi giờ?
6. Đổi thời gian xem lịch sử có làm thay đổi cửa sổ đánh giá monitor không?
7. Vì sao hai widget trên cùng dashboard có thể hiển thị khác nhau?
8. Phạm vi thời gian dài ảnh hưởng cách nhìn một đỉnh ngắn như thế nào?
9. Khi chuyển từ trace sang logs, cần xác nhận lại những phạm vi nào?
10. Một liên kết chia sẻ cần được kiểm tra điều gì để hỗ trợ tái hiện?

Thao tác giao diện tốt là giữ được câu hỏi và phạm vi dữ liệu trong suốt quá trình điều tra. Khi biết mình đang ở đâu, đang tìm gì và đang xem thời điểm nào, bạn có thể sử dụng Datadog nhất quán hơn và chia sẻ bằng chứng để người khác kiểm chứng.