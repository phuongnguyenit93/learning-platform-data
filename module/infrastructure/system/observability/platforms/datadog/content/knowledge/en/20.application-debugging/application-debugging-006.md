# Điều kiện kích hoạt, giới hạn tần suất và thời gian thu thập

## 1. Mục tiêu học tập

Một điểm quan sát động đặt trên phương thức chạy hàng nghìn lần mỗi giây có thể tạo rất nhiều dữ liệu nếu không thu hẹp. Ngược lại, điều kiện quá chặt hoặc thời gian quá ngắn có thể không thu được trường hợp đang cần điều tra. Ba công cụ cần phối hợp là điều kiện kích hoạt, giới hạn tần suất và cửa sổ hoạt động.

Trong ngữ cảnh Dynamic Instrumentation của Datadog, không nên chỉ hỏi “probe đã bật chưa”. Cần hỏi: khi nào nó được phép thu, giới hạn áp dụng cho đơn vị nào, trong bao lâu và làm sao xác nhận nó đã ngừng thu.

Sau bài này, bạn có thể:

- Phân biệt điều kiện runtime với bộ lọc tìm kiếm dữ liệu đã thu.
- Chọn vị trí đánh giá và giá trị có sẵn để biểu diễn một điều kiện có ý nghĩa.
- Đọc rate limit theo probe, process, service hoặc phạm vi thực tế được hỗ trợ.
- Ước lượng lượng dữ liệu khi có nhiều instance, burst và nhiều probe.
- Phân biệt thời gian probe hoạt động, duration của một lần capture và retention.
- Kiểm chứng một kế hoạch thu có giới hạn mà không coi rate limit là bảo đảm overhead bằng không.

Bài dùng mô hình capture dạng bản ghi hoặc snapshot để minh họa. Các loại probe khác, chẳng hạn phép đo được tổng hợp, có thể có đơn vị và cách giới hạn khác. Cần xác nhận đúng semantics của runtime, tracer và loại probe đang dùng.

## 2. Bắt đầu bằng một câu hỏi điều tra

Giả sử một service đôi khi chọn fallback dù dependency dường như còn khỏe. Bạn muốn biết liệu tại thời điểm quyết định, ngân sách thời gian đã thấp hơn ngưỡng ứng dụng cho phép hay chưa.

Một kế hoạch thu tốt có thể tập trung vào:

```text
Workload: checkout-api, staging, version checkout-42.
Vị trí: sau khi ứng dụng tính nhánh xử lý.
Trường hợp quan tâm: nhánh fallback vì ngân sách thời gian.
Dữ liệu: mã nhánh, số lần thử, ngân sách còn lại nếu có sẵn.
Phạm vi: một nhóm instance nhỏ.
Thời gian: một cửa sổ ngắn đủ tạo tình huống trong lab.
```

Bạn không cần thu mọi request hoặc toàn bộ object graph. Điều kiện giúp chọn trường hợp, rate limit giới hạn lượng thu, còn thời gian hoạt động giới hạn vòng đời quan sát.

Nếu không biết dữ liệu nào có thể bác bỏ giả thuyết, chưa nên tăng rate hoặc kéo dài thời gian. Hãy thu hẹp câu hỏi trước.

## 3. Ba cơ chế điều khiển khác nhau

| Cơ chế | Câu hỏi trả lời | Không thay thế cho |
|---|---|---|
| Điều kiện kích hoạt | Lần thực thi này có đúng trường hợp cần xem không? | Giới hạn dữ liệu khi điều kiện thường xuyên đúng |
| Giới hạn tần suất | Trong một phạm vi và khoảng thời gian, được phép thu bao nhiêu? | Chọn đúng nội dung hay đúng case |
| Cửa sổ hoạt động | Probe được phép tiếp tục quan sát đến khi nào? | Retention của dữ liệu đã gửi |
| Giới hạn capture | Mỗi lần thu có kích thước/phạm vi đối tượng thế nào? | Giới hạn số lần thu |

Một probe có điều kiện hiếm nhưng mỗi lần thu object rất lớn vẫn có thể gây chi phí đáng kể. Một probe chỉ thu một bản ghi mỗi giây nhưng chạy trên hàng trăm process vẫn có thể tạo nhiều dữ liệu.

Các cơ chế bổ sung nhau. Không có một con số rate duy nhất đại diện cho toàn bộ mức ảnh hưởng.

## 4. Mô hình từ code đi qua tới dữ liệu nhìn thấy

```mermaid
flowchart LR
    H[Code đi qua điểm quan sát] --> E[Đánh giá điều kiện]
    E --> M{Điều kiện phù hợp?}
    M -->|Không| X[Không capture theo điều kiện]
    M -->|Có| R{Còn được phép thu?}
    R -->|Không| L[Không thu vì giới hạn]
    R -->|Có| C[Capture dữ liệu]
    C --> Q[Đóng gói và gửi]
    Q --> V[Hiển thị theo phạm vi truy vấn]
```

Đây là mô hình khái niệm, không khẳng định thứ tự nội bộ của mọi loại probe Datadog. Một implementation có thể kiểm tra một số giới hạn sớm hơn hoặc có thêm bước kiểm soát.

Khi chẩn đoán, tách các con số:

- Bao nhiêu lần code đi qua mục tiêu.
- Bao nhiêu lần điều kiện được đánh giá thành công.
- Bao nhiêu lần điều kiện đúng.
- Bao nhiêu lần được chọn để capture.
- Bao nhiêu bản ghi được gửi và nhìn thấy.

Nếu cùng đơn vị, cùng phạm vi và cùng cửa sổ, số lần capture theo mô hình không nên được hiểu là số lần code đã chạy. Dữ liệu nhìn thấy còn chịu độ trễ, giới hạn và vận chuyển; retry hoặc cách đếm cũng có thể làm việc đối chiếu cần cẩn thận.

Không mặc định tất cả các bộ đếm này đều có sẵn dưới dạng metric. Đây là những câu hỏi để tìm bằng chứng từ trạng thái probe, dữ liệu chẩn đoán hoặc phép đo ứng dụng được hỗ trợ.

## 5. Điều kiện runtime khác bộ lọc truy vấn

Một điều kiện runtime được áp dụng khi ứng dụng đi qua điểm quan sát, theo cơ chế probe. Nó quyết định có thu dữ liệu tại lần đó hay không.

Một bộ lọc trong giao diện truy vấn chỉ chọn từ dữ liệu đã được gửi và còn truy cập được. Lọc `version=checkout-42` sau khi thu không tự ngăn version khác đã tạo dữ liệu trước đó.

| Thao tác | Ảnh hưởng trực tiếp |
|---|---|
| Chọn service/env/version làm phạm vi probe nếu được hỗ trợ | Thu hẹp process hoặc workload nhận cấu hình |
| Đặt điều kiện tại probe | Thu hẹp các lần thực thi đủ điều kiện capture |
| Đặt rate limit | Hạn chế lượng capture theo semantics áp dụng |
| Lọc ở nơi truy vấn | Thu hẹp dữ liệu đang xem |
| Xóa hoặc vô hiệu hóa probe | Yêu cầu dừng thu mới sau khi thay đổi được áp dụng |

Không thể dùng bộ lọc tìm kiếm để lấy lại trạng thái quá khứ chưa được capture. Dynamic Instrumentation bổ sung quan sát cho những lần chạy sau khi có hiệu lực, không tái dựng tùy ý mọi biến của request đã kết thúc.

## 6. Chọn vị trí đánh giá trước khi viết điều kiện

Một điều kiện chỉ có ý nghĩa nếu dữ liệu cần thiết đã tồn tại tại vị trí đó. Ở đầu phương thức, bạn có thể biết tham số đầu vào nhưng chưa biết kết quả cuối hoặc exception sẽ xảy ra. Sau một nhánh, bạn có thể biết mã quyết định nhưng một biến khác đã ra khỏi scope.

Ví dụ câu hỏi “chỉ thu khi xử lý mất hơn ngưỡng” cần biết duration của hoạt động tương ứng. Không thể tự giả định một probe ở entry đã có elapsed time cuối cùng. Cần loại probe và vị trí hỗ trợ dữ liệu đó, hoặc một giá trị được ứng dụng tính sẵn tại điểm hợp lệ.

Trước khi cấu hình, ghi:

```text
Giá trị cần kiểm tra:
Giá trị được tạo hoặc cập nhật ở đâu:
Điểm quan sát có đọc được không:
Kiểu dữ liệu và trường hợp null:
Có phù hợp khi exception xảy ra không:
Có thay đổi theo version hoặc tối ưu runtime không:
```

Không bịa tên biến đặc biệt như duration, return value hoặc exception context rồi coi đó là API chung. Tên và khả năng truy cập phải theo ngôn ngữ biểu thức cùng loại probe thực tế được hỗ trợ.

## 7. Viết điều kiện có ý nghĩa và chi phí phù hợp

Một điều kiện logic minh họa có thể là:

```text
branchCode là FALLBACK_BUDGET
và retryAttempt lớn hơn 0
```

Đây là mô tả chính sách, không phải cú pháp để dán nguyên vào giao diện Datadog. Cần chuyển sang biểu thức được runtime hỗ trợ và kiểm chứng với dữ liệu giả.

Ưu tiên các giá trị ổn định, nhỏ và gần câu hỏi điều tra: mã nhánh, trạng thái, số lần thử hoặc một ngưỡng số rõ ràng. Tránh duyệt collection lớn, serialize đối tượng hoặc thực hiện thao tác phức tạp chỉ để quyết định có ghi hay không.

Cần kiểm tra:

- Giá trị có thể null hoặc không tồn tại ở một số nhánh không?
- So sánh đang theo kiểu số, chuỗi hay enum?
- Ngưỡng có dùng đúng đơn vị milliseconds, seconds hay bytes không?
- Biểu thức có hợp lệ trên các version được nhắm tới không?
- Khi đánh giá lỗi, probe báo trạng thái và xử lý thế nào theo implementation?

Không giả định có thể gọi tùy ý mọi phương thức trong điều kiện. Dùng ngôn ngữ biểu thức và thao tác được hỗ trợ. Một điều kiện ít tạo dữ liệu vẫn có thể được kiểm tra rất nhiều lần trên đường nóng.

## 8. Điều kiện nhạy cảm và dữ liệu nhận diện

Có thể cần thu hẹp tới một trường hợp thử nghiệm hoặc một hoạt động cụ thể. Dùng định danh lab không nhạy cảm và phạm vi nhỏ giúp kiểm chứng rõ hơn.

Tuy nhiên, việc dùng một giá trị trong điều kiện không có nghĩa nên ghi toàn bộ dữ liệu chứa giá trị đó. Ví dụ để nhận diện một nhánh xử lý, bạn không cần capture request body hoặc token.

Không dùng dữ liệu cá nhân làm điều kiện theo thói quen khi một mã nhánh hoặc định danh thử nghiệm đã đủ. Nếu cần điều tra một request cụ thể, phải biết giá trị có sẵn ở điểm đó, được phép dùng và không vô tình trở thành nhãn tổng hợp cho mọi metric.

Điều kiện và fingerprint/tag là các khái niệm khác nhau. Một request ID có thể hữu ích trong điều tra một lần xử lý theo cơ chế phù hợp, nhưng không phải vì thế mà trở thành chiều metric hoặc khóa nhóm lỗi ổn định.

## 9. Rate limit phải có đơn vị và phạm vi

Câu nói “giới hạn một lần mỗi giây” còn thiếu thông tin. Bạn cần biết:

```text
Một lần là một snapshot, log, sự kiện hay đơn vị khác?
Mỗi probe hay tổng tất cả probe?
Mỗi process, mỗi host, service hay phạm vi nào?
Cửa sổ tính như thế nào?
Có cho phép burst không?
Giới hạn trước hay sau điều kiện?
Các giới hạn khác có cùng áp dụng không?
```

Tên thiết lập, giá trị mặc định và cách tính phụ thuộc loại probe cùng runtime. Không suy ra giới hạn theo fleet nếu tài liệu hoặc trạng thái thực tế chỉ nói về một process.

Một giới hạn có thể là quota hoặc cơ chế trung bình cho phép burst, thay vì một nhịp đều tuyệt đối. Vì vậy, “r bản ghi/giây” không luôn có nghĩa cứ đúng mỗi `1/r` giây sẽ xuất hiện một bản ghi.

Cũng không tự coi rate limiting là lấy mẫu ngẫu nhiên. Dữ liệu được chọn có thể lệch theo thứ tự đến, burst, process hoặc điều kiện. Nó có thể đủ cho chẩn đoán nhưng không tự đại diện thống kê cho mọi request.

## 10. Nhiều instance làm tổng lượng thu tăng

Giả sử trong một ví dụ đơn giản:

```text
Giới hạn giả định: 1 capture/giây/probe/process
Số process: 10
Số probe: 1
Thời gian hoạt động: 300 giây
Mọi process luôn có đủ lần match
```

Theo mô hình đó, lượng capture danh nghĩa tối đa là:

```text
1 × 10 × 1 × 300 = 3.000 bản ghi
```

Nếu mỗi bản ghi trung bình 8 KiB, payload thô theo phép tính là:

```text
3.000 × 8 KiB = 24.000 KiB ≈ 23,4 MiB
```

Đây chỉ là ước lượng kỹ thuật theo giả định, chưa gồm metadata, overhead vận chuyển, nén, burst hoặc giới hạn khác. Nó không phải dự đoán chi phí sản phẩm.

Nếu mở thêm ba probe tương tự trên cùng fleet, tổng có thể tăng theo số probe nếu không có giới hạn chia sẻ khác. Nếu autoscaling tăng process từ 10 lên 30, giới hạn mỗi process có thể làm tổng tăng tương ứng.

Trước khi mở rộng, xác nhận phạm vi thật của rate limit. Một giá trị nhỏ trên màn hình chưa đủ bảo đảm tổng dữ liệu nhỏ.

## 11. Giới hạn số lần thu khác giới hạn kích thước

Hai kế hoạch đều thu một bản ghi mỗi giây nhưng có thể tạo lượng dữ liệu và overhead rất khác nhau:

| Kế hoạch | Nội dung mỗi lần thu | Khác biệt chính |
|---|---|---|
| A | Vài giá trị số và mã nhánh | Payload nhỏ, dễ đối chiếu |
| B | Object graph sâu và collection lớn | Có thể tốn capture/serialize và truyền nhiều hơn |

Cần phối hợp tần suất với độ sâu, số phần tử, độ dài chuỗi và trường được capture theo khả năng công cụ. Không mặc định các giới hạn giống nhau ở mọi runtime.

Nếu chỉ cần biết vì sao chọn nhánh fallback, thường không cần thu mọi đối tượng đi qua. Capture tối thiểu cũng giúp tránh lộ dữ liệu và giảm khó khăn khi đọc kết quả.

Một giới hạn byte hoặc độ sâu không thay thế kiểm tra dữ liệu thật. Bản ghi nhỏ vẫn có thể chứa token hoặc thông tin nhạy cảm trong một trường ngắn.

## 12. Rate thấp không đồng nghĩa overhead bằng không

Một mô hình chi phí đơn giản là:

```text
Chi phí quan sát
    phụ thuộc số lần đi qua và kiểm tra probe
    cộng chi phí điều kiện
    cộng chi phí các lần capture
    cộng đóng gói, buffer và gửi
```

Đây là cách suy nghĩ, không phải công thức chính xác của implementation. Rate limit có thể hạn chế mạnh số capture, nhưng phần kiểm tra trước capture vẫn có thể hiện diện.

Với một method rất nóng, một điều kiện nhỏ cũng được lặp nhiều lần. Với một capture lớn, số lần ít vẫn có thể ảnh hưởng allocation hoặc GC. Vì vậy cần đo trên workload đại diện.

Theo dõi latency, lỗi, CPU, bộ nhớ, allocation/GC, throughput và lượng dữ liệu. So cùng workload trước/sau; không tự gán mọi thay đổi cho probe nếu traffic hoặc dependency cũng đổi.

Nếu overhead không phù hợp, thu hẹp vị trí hoặc phạm vi, đơn giản hóa điều kiện, giảm dữ liệu và thời gian hoạt động theo khả năng hỗ trợ. Không chỉ giảm rate rồi coi mọi rủi ro kỹ thuật đã hết.

## 13. Thời gian hiếm gặp và khả năng không thu được mẫu

Một điều kiện rất hiếm có thể không xảy ra trong cửa sổ ngắn. Không có bản ghi không đồng nghĩa điều kiện không bao giờ đúng.

Ví dụ minh họa: nếu mỗi lần chạy độc lập có xác suất 1% gặp trường hợp quan tâm, sau 100 lần vẫn có thể không gặp trường hợp nào. Theo mô hình độc lập này, xác suất không gặp là:

```text
(1 - 0,01)^100 ≈ 36,6%
```

Thực tế lỗi thường không độc lập: chúng có thể đi theo burst, dữ liệu, region hoặc version. Vì vậy không dùng con số trên làm bảo đảm; nó chỉ cho thấy “100 lần chưa thấy” vẫn có thể là dữ liệu chưa đủ.

Có ba hướng điều chỉnh khác nhau:

- Tạo trường hợp trong lab bằng dữ liệu giả có kiểm soát.
- Chọn đúng phạm vi nơi điều kiện có khả năng xuất hiện.
- Kéo dài cửa sổ trong giới hạn hợp lý khi đã hiểu lượng dữ liệu và tác động.

Tăng rate không giúp nếu không có lần nào match. Nới điều kiện quá rộng có thể tạo nhiều dữ liệu không liên quan và dùng hết ngân sách trước trường hợp cần xem.

## 14. Bốn loại thời gian không được gộp

| Khái niệm | Nó mô tả |
|---|---|
| Thời điểm cấu hình được tạo | Khi yêu cầu probe tồn tại ở phía điều khiển |
| Cửa sổ probe có hiệu lực | Khi process thực sự có thể áp dụng và thu dữ liệu |
| Duration của một lần xử lý/capture | Một hoạt động hoặc thao tác thu kéo dài bao lâu |
| Retention | Dữ liệu đã gửi được giữ và truy cập theo chính sách nào |

Ví dụ một kế hoạch có cửa sổ thu 5 phút không có nghĩa dữ liệu tự bị xóa sau 5 phút. Ngược lại, retention dài không làm probe tự tiếp tục thu sau khi đã vô hiệu hóa.

TTL hoặc thời gian hết hạn, nếu loại probe hỗ trợ, cần được hiểu rõ: bắt đầu tính từ khi tạo, khi bật, khi process nhận hay mốc khác? Thay đổi cấu hình có làm tính lại thời gian không? Không tự chọn một cách diễn giải.

Nếu không có cơ chế tự hết hạn phù hợp, dùng quy trình có người chịu trách nhiệm dừng và xác nhận. Ghi mốc kết thúc ngay từ đầu; đừng để probe tạm thời chạy vô thời hạn chỉ vì chưa ai nhớ xóa.

## 15. Phân phối cấu hình không phải một khoảnh khắc chung

Một fleet có nhiều process có thể nhận cấu hình ở các thời điểm khác nhau. Process mới do autoscaling hoặc restart cũng cần được kiểm tra theo cơ chế hỗ trợ.

Timeline minh họa:

```text
T0       tạo yêu cầu bật probe
T0+...   process A nhận và áp dụng
T0+...   process B nhận muộn hơn
T1       yêu cầu vô hiệu hóa
T1+...   các process lần lượt áp dụng thay đổi
T2       dữ liệu đã capture trước đó tiếp tục tới nơi xem
```

Các dấu `...` không đại diện một độ trễ cố định. Cần dùng trạng thái và timestamp thực tế.

Nếu yêu cầu “chỉ thu trong khoảng này” có ý nghĩa chặt chẽ, cần hiểu semantics của TTL và phân phối, không chỉ lịch người dùng bấm nút. Chọn phạm vi nhỏ, quan sát trạng thái và dự phòng độ trễ theo cơ chế vận hành.

Không kết luận probe còn capture mới chỉ vì có dữ liệu xuất hiện sau thao tác tắt. Kiểm tra thời gian sự kiện, process và khả năng dữ liệu đang chờ gửi. Đồng thời, cũng không coi yêu cầu tắt đã được tạo là bằng chứng mọi process đều ngừng thu.

## 16. Kế hoạch thu có giới hạn

Một kế hoạch minh họa có thể ghi bằng ngôn ngữ vận hành:

```text
Câu hỏi: fallback có liên quan đến ngân sách thời gian không?
Mục tiêu: checkout-api / staging / checkout-42.
Vị trí: sau điểm ứng dụng chọn nhánh.
Điều kiện: nhánh FALLBACK_BUDGET và lần thử lớn hơn 0.
Dữ liệu: branchCode, retryAttempt, remainingBudgetMs nếu có sẵn.
Phạm vi: một nhóm process đã chọn và được xác nhận.
Rate: theo đơn vị/phạm vi được runtime hỗ trợ, có ước lượng tổng fleet.
Cửa sổ: ngắn, đủ tạo các case lab đã biết.
Dừng sớm: đã có bằng chứng đủ hoặc có dấu hiệu ảnh hưởng.
Kết thúc: vô hiệu hóa và kiểm tra trạng thái các process liên quan.
```

Đây là mẫu kế hoạch, không phải cấu hình YAML/JSON có thể áp dụng trực tiếp. Từng trường phải chuyển sang cơ chế thực tế của sản phẩm và loại probe.

Dừng sớm có thể do đã trả lời được câu hỏi, dữ liệu không phù hợp hoặc overhead tăng. Không cần giữ probe tới hết thời gian chỉ vì ban đầu đã đặt cửa sổ dài hơn.

## 17. Kiểm chứng điều kiện bằng các case biết trước

Trong lab, tạo ít nhất hai nhóm:

- Case âm: code đi qua mục tiêu nhưng điều kiện không thỏa.
- Case dương: code đi qua mục tiêu và điều kiện thỏa.

Nếu có thể, thêm case null, biên ngưỡng và đường exception. Mục tiêu là hiểu chính xác điều kiện, không phải tạo thật nhiều bản ghi.

| Case | Điều muốn kiểm tra |
|---|---|
| Giá trị ngay dưới ngưỡng | Phép so sánh có đúng hướng không |
| Bằng ngưỡng | Dùng lớn hơn hay lớn hơn hoặc bằng |
| Null/không có giá trị | Biểu thức và trạng thái lỗi đánh giá |
| Nhánh khác | Không capture nhầm trường hợp ngoài câu hỏi |
| Version khác | Phạm vi nhắm mục tiêu và biến có còn hợp lệ không |
| Nhiều lần liên tiếp | Điều kiện đúng khác với mọi lần đều được rate cho thu |

Không suy ra điều kiện sai chỉ vì case dương không có bản ghi khi rate đã bị dùng hết. Tách kiểm tra predicate khỏi kiểm tra quota bằng workload nhỏ, thời gian rõ và trạng thái hỗ trợ.

## 18. Kiểm chứng rate và lượng dữ liệu

Sau khi biết điều kiện đúng, tạo các lần match có kiểm soát. Ghi số lần gửi, process thực hiện và cửa sổ quan sát.

So sánh:

```text
Số lần ứng dụng đã chạy case:
Số lần dự kiến match:
Phạm vi rate được cấu hình:
Số capture hoặc dữ liệu quan sát được:
Độ trễ gửi và thời gian truy vấn:
Kích thước bản ghi đại diện:
```

Nếu có burst, đừng chỉ nhìn một giây đơn lẻ rồi kết luận vi phạm. Cần biết cơ chế cửa sổ hoặc quota. Nếu không có bằng chứng về semantics cụ thể, ghi giới hạn của phép kiểm tra thay vì tự suy ra thuật toán.

Với nhiều process, kiểm tra từng process hoặc nhóm có thể đối chiếu trước khi cộng toàn fleet. Một tổng lớn có thể đúng với giới hạn per-process. Một tổng nhỏ cũng có thể do chỉ vài process thực sự nhận traffic hoặc probe.

Đối với metric probe hoặc loại dữ liệu được tổng hợp, phân biệt số lần cập nhật phép đo với số bản ghi được gửi. Không dùng công thức snapshot để diễn giải mọi loại probe.

## 19. Tình huống: chỉ muốn một mẫu nhưng thu hàng nghìn bản ghi

Người vận hành đặt rate nhỏ trên một probe và cho chạy 10 phút. Service có nhiều instance và autoscaling tăng số process trong khoảng đó. Điều kiện thường xuyên đúng, mỗi capture chứa nhiều dữ liệu.

Nguyên nhân không nhất thiết là limiter hỏng. Kế hoạch đã thiếu:

- Phạm vi áp dụng rate.
- Số process có thể tham gia.
- Số probe cùng hoạt động.
- Kích thước mỗi capture.
- Cách xác nhận và dừng sau khi đủ bằng chứng.

Cách sửa là thu hẹp workload, kiểm tra semantics per-process/per-probe, giảm dữ liệu và đặt cửa sổ phù hợp. Nếu công cụ có giới hạn tổng hoặc cơ chế một lần theo loại probe, chỉ dùng sau khi xác nhận hỗ trợ; không giả định một trường rate chung tự mang ý nghĩa đó.

“Thu một mẫu hữu ích” là mục tiêu điều tra. Nó cần một kế hoạch rõ hơn câu “đặt rate bằng một”.

## 20. Tình huống: không thu được lỗi hiếm

Một probe chỉ thu khi một giá trị lỗi xuất hiện, trong 2 phút. Không có dữ liệu nên đội vận hành tăng rate nhiều lần nhưng vẫn không thấy gì.

Điều tra có thể cho thấy:

1. Probe đặt ở entry, trong khi giá trị được tính ở đoạn sau.
2. Phần lớn request đi vào version khác.
3. Case hiếm chưa thực sự xảy ra trong cửa sổ.
4. Một biến có thể null khiến điều kiện không đánh giá như mong muốn.
5. Dữ liệu có nhưng bộ lọc thời gian hoặc quyền xem không phù hợp.

Rate chỉ là một lớp. Nếu chưa có lần match hợp lệ, tăng rate không giải quyết vấn đề. Xác nhận code path và predicate bằng case lab, rồi mới quyết định có cần cửa sổ dài hơn hoặc phạm vi khác.

## 21. Chẩn đoán theo bước cuối đã xác nhận

| Bằng chứng cuối cùng đã có | Kiểm tra kế tiếp |
|---|---|
| Probe được tạo | Process có nhận và áp dụng không |
| Probe được áp dụng | Code có đi qua đúng vị trí không |
| Code đã đi qua | Giá trị và điều kiện có hợp lệ không |
| Điều kiện đúng | Rate, quota và giới hạn khác còn cho phép không |
| Đã capture | Đóng gói, gửi, buffer và lỗi vận chuyển |
| Dữ liệu đã tới | Time range, bộ lọc, quyền và retention |
| Đã yêu cầu tắt | Process đã áp dụng và còn capture mới không |
| Không còn capture mới | Dữ liệu đến muộn có thuộc thời điểm trước không |

Cách này tránh đổi đồng thời điều kiện, rate, thời gian và cấu hình nền. Mỗi thay đổi nên có mục tiêu cùng bằng chứng mong đợi để giữ khả năng giải thích kết quả.

Không dump toàn bộ biến hoặc secret để kiểm tra một điều kiện. Dùng dữ liệu giả và thông tin chẩn đoán phạm vi hẹp, đồng thời kiểm tra dữ liệu capture thực tế trước khi mở rộng.

## 22. Mẫu ghi nhận kế hoạch và kết quả

```text
Câu hỏi điều tra:
Service / env / version:
Process hoặc nhóm workload:
Loại probe và runtime:

Điều kiện:
Vị trí và dữ liệu có sẵn:
Biểu thức/ý nghĩa logic:
Case âm / dương / biên / null:

Giới hạn:
Đơn vị capture:
Rate và phạm vi áp dụng:
Burst/cửa sổ theo semantics đã xác nhận:
Số probe / số process dự kiến:
Kích thước capture và ước lượng tổng:

Thời gian:
Mốc tạo và mốc có hiệu lực:
Cửa sổ dự kiến / TTL nếu có:
Điều kiện dừng sớm:
Người chịu trách nhiệm dừng:

Kết quả:
Hit / match / capture / delivery có bằng chứng gì:
Dữ liệu đủ trả lời câu hỏi chưa:
Latency / CPU / bộ nhớ / GC thay đổi ra sao:
Thời điểm yêu cầu tắt và xác nhận áp dụng:
Giới hạn dữ liệu và retention:
```

Mẫu giúp người khác biết chính xác giới hạn nào đã được xác nhận và giới hạn nào mới là giả định.

## 23. Câu hỏi tự kiểm tra

1. Điều kiện runtime khác với bộ lọc tìm kiếm sau thu thập như thế nào?
2. Vì sao một điều kiện dùng kết quả cuối không tự hợp lệ ở đầu phương thức?
3. “Một capture mỗi giây” còn thiếu những thông tin phạm vi nào?
4. Rate per-process thay đổi tổng dữ liệu ra sao khi autoscaling?
5. Vì sao rate limiting không nhất thiết là lấy mẫu ngẫu nhiên đại diện cho mọi request?
6. Rate thấp có bảo đảm overhead không đáng kể không?
7. Giới hạn số capture và giới hạn kích thước mỗi capture bổ sung nhau thế nào?
8. Nếu một case hiếm chưa xuất hiện, tăng rate có giúp không?
9. Cửa sổ thu 5 phút khác retention 5 phút ở đâu?
10. Vì sao bấm tắt chưa đủ chứng minh mọi process đã dừng thu?
11. Dữ liệu xuất hiện sau thao tác tắt cần được kiểm tra những timestamp nào?
12. Với metric probe, vì sao không dùng số bản ghi gửi để suy ra trực tiếp số lần code chạy?

Hãy mô tả mỗi kế hoạch bằng điều kiện, đơn vị rate, phạm vi process, kích thước dữ liệu và mốc kết thúc. Những giới hạn rõ ràng giúp quan sát đúng trường hợp cần điều tra, kiểm soát ảnh hưởng và dừng thu khi đã có đủ bằng chứng.
