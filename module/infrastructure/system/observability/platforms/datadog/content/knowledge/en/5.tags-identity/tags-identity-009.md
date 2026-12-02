# Cardinality và tác động của user_id, request_id đến metrics

Một metric đếm request có thể chỉ cần môi trường, dịch vụ, loại thao tác và kết quả. Nếu thêm `user_id`, metric được tách theo từng người dùng. Nếu thêm `request_id`, mỗi lần gọi có thể tạo một tổ hợp tag riêng. Dữ liệu vẫn mang tên metric cũ, nhưng số chuỗi dữ liệu và công việc xử lý có thể tăng rất mạnh.

Trong Datadog, thiết kế tag ảnh hưởng trực tiếp đến cách tổng hợp, truy vấn, tài nguyên thu thập và mức sử dụng metrics. Bài học giải thích cardinality bằng các tổ hợp thực tế, chỉ ra vì sao định danh từng người dùng hoặc request thường không phù hợp làm chiều của metrics vận hành tổng quát, và cách giữ khả năng điều tra qua logs hoặc traces.

Các con số trong bài là ví dụ đếm tổ hợp dữ liệu. Chúng không phải công thức tính hóa đơn, giá hoặc cam kết mức sử dụng của một sản phẩm Datadog cụ thể.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích cardinality của một tag và của tập tổ hợp tag.
- Đếm số chuỗi khác nhau trong một ví dụ có `user_id` và `request_id`.
- Phân biệt số lần gửi metric với số chuỗi metric.
- Nhận diện định danh động bị giấu trong URL, thông báo lỗi hoặc version.
- Chọn các chiều hữu hạn phục vụ câu hỏi vận hành.
- Giữ dữ liệu điều tra chi tiết ở nơi phù hợp và hiểu chi phí của lựa chọn đó.
- Kiểm tra tác động trước và sau khi thay đổi tag.

Bạn nên biết metric có tên, giá trị, thời gian và các tag. Không cần gửi dữ liệu thật để thực hiện bài tập tính toán.

## 2. Cardinality là số lượng giá trị hoặc tổ hợp khác nhau

Với một tag, cardinality có thể được hiểu là số giá trị khác nhau trong phạm vi đang xét.

```text
Tag env có các giá trị:
lab, staging, production

Cardinality của env trong tập dữ liệu này: 3.
```

Với metric, điều cần quan tâm thường là số tổ hợp định danh khác nhau, gồm tên metric và tập chiều liên quan theo mô hình thu thập. Host hoặc metadata khác cũng có thể tham gia ngữ cảnh của chuỗi dữ liệu.

Ví dụ hai mẫu cùng metric:

```text
shop.checkout.requests{env:production,service:checkout-api,status_class:2xx}
shop.checkout.requests{env:production,service:checkout-api,status_class:5xx}
```

Chúng thuộc hai tổ hợp khác nhau vì `status_class` khác nhau. Gửi lặp lại mẫu với cùng tập tag không tạo một tổ hợp mới chỉ vì thời điểm thay đổi.

### Số lần gửi khác số chuỗi

```text
1.000 lần gửi, cùng tên metric và cùng tập tag
→ Có thể vẫn chỉ là một chuỗi logic trong ví dụ.

1.000 lần gửi, mỗi lần có một request_id khác nhau
→ Có thể có 1.000 chuỗi logic trong cùng điều kiện còn lại.
```

Cách xử lý và tính mức sử dụng thực tế còn phụ thuộc loại metric, pipeline, khoảng đánh giá và sản phẩm. Ví dụ này chỉ tách hai khái niệm thường bị nhầm.

## 3. Ví dụ đếm chính xác với user_id và request_id

Giả sử có:

- Một tên metric đếm request.
- Một dịch vụ, một môi trường, một route, một nguồn host và một loại kết quả cố định.
- 100 người dùng.
- Mỗi người dùng tạo 10 request.
- Tổng cộng 1.000 request, mỗi request có một ID riêng.

| Bộ tag bổ sung | Số tổ hợp khác nhau trong ví dụ | Vì sao? |
| --- | --- | --- |
| Không có ID | 1 | Mọi request có cùng chiều metric |
| Chỉ có `user_id` | 100 | Một tổ hợp cho mỗi người dùng |
| Chỉ có `request_id` | 1.000 | Mỗi request có ID riêng |
| Có cả `user_id` và `request_id` | 1.000 | Mỗi request chỉ thuộc một người dùng trong tập giả định |

Dòng cuối không phải 100 nhân 1.000. Các chiều có quan hệ: một request ID cụ thể gắn với một user ID trong dữ liệu đã cho. Phải đếm tổ hợp thực tế, không nhân mọi số lượng một cách máy móc.

Nếu cùng một request được ghi từ nhiều nguồn với các chiều khác nhau, số tổ hợp có thể khác. Mọi phép tính cần nêu rõ những chiều nào được giữ cố định và phạm vi thời gian nào đang xét.

### Phép nhân là giới hạn tiềm năng, không phải lúc nào cũng là thực tế

Một metric có 2 môi trường, 3 vùng, 5 route và 2 lớp kết quả có tối đa 60 tổ hợp nếu mọi kết hợp đều xuất hiện và không xét thêm chiều khác.

Nếu mỗi môi trường chỉ chạy ở một số vùng hoặc một route không có mọi lớp kết quả, số tổ hợp thực tế thấp hơn. Thêm một chiều ID rất lớn vẫn có thể làm số tổ hợp tăng đáng kể, nhưng không nên dùng tích lý thuyết đó như số liệu đã quan sát.

## 4. Vì sao request_id làm metric bị chia nhỏ?

Counter hữu ích vì nhiều sự kiện được tổng hợp vào các chuỗi có ý nghĩa. Khi mỗi request có tag riêng, các sự kiện khó gom vào cùng ngữ cảnh tại nơi thu thập.

Ví dụ DogStatsD với dữ liệu minh họa:

```text
shop.checkout.requests:1|c|#env:production,service:checkout-api,route:create_order,status_class:2xx,user_id:u123,request_id:r001
shop.checkout.requests:1|c|#env:production,service:checkout-api,route:create_order,status_class:2xx,user_id:u123,request_id:r002
```

Hai dòng tạo hai tập tag khác nhau chỉ vì `request_id`. Nếu mục tiêu là biết số request tạo đơn thành công, chi tiết đó không cần thiết cho metric tổng hợp.

Phiên bản hướng tới câu hỏi vận hành:

```text
shop.checkout.requests:1|c|#env:production,service:checkout-api,route:create_order,status_class:2xx
```

Các request cùng loại được tổng hợp theo cùng bộ chiều. Khả năng tìm từng request cần được thiết kế bằng dữ liệu chi tiết khác, không phải đưa mọi ID vào counter này.

### Có thể vẫn tổng số qua nhiều chuỗi nhưng phải trả chi phí xử lý

High cardinality không có nghĩa mọi truy vấn tổng số đều sai. Nếu dữ liệu đầy đủ và truy vấn đúng, bạn vẫn có thể cộng qua nhiều chuỗi.

Vấn đề là phải thu thập, quản lý và truy vấn một số lượng ngữ cảnh lớn để trả lời một câu hỏi vốn chỉ cần một tập chiều nhỏ. Danh mục lớn cũng làm việc phân nhóm, tìm nguồn và xây cảnh báo khó hơn.

## 5. Tác động tới hệ thống thu thập và vận hành

### Ngữ cảnh cần được giữ và xử lý nhiều hơn

Mỗi tổ hợp có thể cần trạng thái tổng hợp, dữ liệu chờ gửi hoặc metadata theo pipeline. Khi số tổ hợp tăng nhanh, tài nguyên CPU, bộ nhớ và khối lượng chuyển tiếp có thể tăng.

Mức tác động phụ thuộc implementation, loại metric, chu kỳ và lưu lượng; không có một ngưỡng chung cho mọi Agent hoặc mọi workload.

### Truy vấn và giao diện khó sử dụng hơn

Một danh sách có hàng triệu request ID thường không giúp người trực xác định nhóm lỗi. Các giới hạn kết quả hoặc chế độ hiển thị top nhóm có thể khiến bạn chỉ nhìn một phần tập dữ liệu.

Giới hạn số dòng trên biểu đồ không làm các chuỗi đã được thu thập biến mất. Cũng không nên lấy một tập top nhóm làm mẫu số cho toàn dịch vụ nếu truy vấn không bao phủ toàn bộ dữ liệu cần thiết.

### Cảnh báo bị chia thành quá nhiều nhóm

Nếu monitor phân nhóm theo ID từng request hoặc từng người dùng, có thể xuất hiện quá nhiều nhóm nhỏ, ít mẫu và khó có hành động vận hành rõ ràng.

Một nhóm chỉ có một request sẽ có tỷ lệ lỗi 0% hoặc 100%, nhưng điều đó chưa nói lên sức khỏe tổng thể. Chọn chiều phân nhóm theo trách nhiệm xử lý, tác động và số lượng mẫu cần thiết.

### Mức sử dụng và chi phí có thể tăng

Custom metrics và những dữ liệu được sinh từ pipeline khác có cách tính mức sử dụng tùy sản phẩm. Số tổ hợp tag, loại metric, các giá trị tổng hợp và cấu hình liên quan đều có thể ảnh hưởng.

Không đồng nhất một chuỗi logic trong ví dụ với một đơn vị tính phí trong mọi trường hợp. Ví dụ, histogram hoặc distribution có cơ chế và các kết quả tổng hợp riêng; cần kiểm tra mô hình sử dụng của loại dữ liệu thực tế.

## 6. user_id có vấn đề gì khác request_id?

`user_id` thường ít giá trị hơn `request_id`, nhưng số người dùng vẫn có thể rất lớn và tăng theo thời gian. Một người có thể xuất hiện ở nhiều route, vùng, phiên bản và trạng thái, tạo thêm nhiều tổ hợp.

Trước khi dùng user ID làm tag metric, hỏi:

- Câu hỏi vận hành có thực sự cần một chuỗi cho mỗi người dùng không?
- Tổng số người dùng và số tổ hợp trong khoảng sử dụng là bao nhiêu?
- Người trực có thể hành động theo chiều này không?
- Dữ liệu có nhạy cảm hoặc có thể liên hệ tới cá nhân không?
- Có loại dữ liệu hoặc hệ thống phù hợp hơn cho phân tích chi tiết không?

Có những bài toán giới hạn cần theo dõi từng đối tượng, nhưng chúng cần ngân sách và thiết kế rõ. Không dùng `user_id` làm tag mặc định trong thư viện metrics dùng chung của mọi dịch vụ.

### Hash ID không làm cardinality tự giảm

Nếu mỗi user ID được chuyển thành một hash riêng và không xảy ra trùng trong phạm vi sử dụng, số giá trị khác nhau gần như giữ nguyên. Chuỗi trông khó đọc hơn nhưng vẫn tạo số chiều tương tự.

Hash cũng không tự loại bỏ mọi yêu cầu bảo vệ dữ liệu. Một giá trị có thể liên kết lại hoặc dùng để theo dõi cùng một chủ thể vẫn cần được quản trị phù hợp.

Cắt ngắn ID đến mức xảy ra trùng có thể làm mất ý nghĩa hoặc tạo kết quả khó giải thích. Nếu chủ động chia vào một số bucket hữu hạn, hãy ghi rõ đó là dữ liệu theo bucket, không còn là số liệu từng người dùng.

## 7. Những chiều thay thế có giới hạn

Khi cần phân biệt hành vi giữa các nhóm, chọn chiều hữu hạn và có giá trị vận hành.

| Nhu cầu | Chiều có thể xem xét | Điều kiện |
| --- | --- | --- |
| Phân biệt môi trường | `env` | Tập giá trị được quản lý |
| Phân biệt công việc | Route chuẩn hóa hoặc loại job | Không chứa ID riêng |
| Phân biệt kết quả | Lớp trạng thái hoặc loại lỗi ổn định | Không dùng toàn bộ thông báo động |
| Phân biệt gói dịch vụ | Nhóm gói hoặc tier | Tập giá trị hữu hạn, không chứa thông tin cá nhân không cần thiết |
| Phân biệt nơi chạy | Vùng hoặc nhóm triển khai | Phù hợp với câu hỏi và cơ chế thu thập |
| So sánh phát hành | `version` | Đại diện artefact, không đổi theo request |

Không thêm tất cả những chiều này vào mọi metric. Mỗi chiều cần một câu hỏi cụ thể và một ước lượng tác động.

Ví dụ, một metric về số checkout thất bại có thể cần route và lớp kết quả. Một metric đo độ sâu hàng đợi có thể không cần route HTTP hoặc tier người dùng.

## 8. Định danh động có thể ẩn trong các tên khác

Không chỉ các tag có tên `user_id` hoặc `request_id` mới tạo cardinality cao.

| Dữ liệu bị đưa vào chiều metric | Vấn đề | Hướng chuẩn hóa |
| --- | --- | --- |
| `url:/users/123/orders/987` | ID nằm trong đường dẫn | Route template hoặc tên thao tác |
| `error:timeout for request r001` | Thông báo thay đổi theo request | Loại lỗi hữu hạn |
| `session:...` | Mỗi phiên tạo giá trị mới | Giữ chi tiết trong dữ liệu sự kiện phù hợp |
| `timestamp:...` | Mỗi thời điểm tạo giá trị khác | Thời gian là trục dữ liệu, không phải tag tùy ý |
| `duration:487.312` | Giá trị đo bị biến thành chiều | Gửi duration làm giá trị hoặc phân bố phù hợp |
| `service:api-pod-abc` | Dịch vụ đổi tên theo instance | Service logic ổn định; instance ở metadata phù hợp |

Định danh container, pod và metadata nền tảng cũng có thể rất nhiều giá trị. Một số pipeline hỗ trợ mức cardinality cho metadata tự động; cần hiểu loại dữ liệu nào bị ảnh hưởng.

Không giả định một lựa chọn cardinality thấp của Agent sẽ tự loại mọi `user_id` hoặc `request_id` mà mã ứng dụng đã gửi tường minh. Chẳng hạn, cấu hình cardinality cho enrichment DogStatsD cần được phân biệt với tập tag do client tự đưa vào payload.

## 9. Giữ chi tiết điều tra trong logs và traces

Metric trả lời câu hỏi về số lượng, xu hướng và phân bố. Logs hoặc traces có thể hỗ trợ điều tra một sự kiện hoặc lần xử lý cụ thể khi được thiết kế và thu thập phù hợp.

Ví dụ log minh họa:

```json
{
  "timestamp": "2026-02-10T09:00:00Z",
  "service": "checkout-api",
  "env": "production",
  "event": "checkout_completed",
  "result": "success",
  "request_id": "r001",
  "user_ref": "u123"
}
```

Các ID trong ví dụ chỉ là dữ liệu giả. Việc lưu user reference cần có mục đích, quyền truy cập và chính sách bảo vệ phù hợp. Không phải mọi log đều cần cả hai định danh.

### Logs và traces cũng có chi phí cùng giới hạn

Chuyển ID khỏi metrics không biến việc lưu chi tiết thành miễn phí. Logs và traces có khối lượng, thời gian lưu, chính sách chọn lọc, quyền truy cập và chi phí riêng.

Một trace bị sampling hoặc một log bị lọc có thể không tìm lại được. Nếu nhu cầu là lưu đầy đủ lịch sử giao dịch hoặc số liệu nghiệp vụ chính xác, cần hệ thống ghi nhận có đảm bảo phù hợp; không mặc định telemetry đã đáp ứng yêu cầu đó.

### Kết nối các loại tín hiệu

Dùng `env`, `service`, `version` và khoảng thời gian để thu hẹp phạm vi. Với điều tra từng request, cấu hình trace context hoặc ID tương thích theo cơ chế hỗ trợ.

Một trường tùy ý tên `request_id` không tự tạo trace correlation trong Datadog. Cần kiểm tra định dạng, pipeline và dữ liệu thực tế.

## 10. Tổng hợp đúng sau khi bỏ chiều ID

Nếu bỏ `user_id` khỏi một metric đếm lỗi và metric đếm request, bạn vẫn có thể giữ tổng số theo những chiều còn lại, miễn là cơ chế phát và tổng hợp đúng.

Tỷ lệ lỗi toàn nhóm nên được tính từ các số đếm tương ứng:

```text
Tỷ lệ lỗi = tổng request lỗi / tổng request
```

Không lấy trung bình đơn giản tỷ lệ lỗi của từng người dùng nếu số request khác nhau.

Ví dụ:

| Người dùng | Request | Lỗi | Tỷ lệ lỗi riêng |
| --- | --- | --- | --- |
| A | 1 | 1 | 100% |
| B | 999 | 0 | 0% |

Tỷ lệ lỗi toàn bộ là 1 trên 1.000, tức 0,1%. Trung bình hai tỷ lệ riêng là 50%, trả lời một câu hỏi khác và gây hiểu nhầm nếu gọi là tỷ lệ lỗi request toàn dịch vụ.

### Phân vị cũng không cộng hoặc trung bình tùy ý

Không tính P95 toàn dịch vụ bằng cách lấy trung bình P95 từng người dùng hoặc từng instance. Khi cần phân bố độ trễ, chọn loại metric và cách tổng hợp hỗ trợ câu hỏi đó.

### Giảm cardinality khác sampling sự kiện

Bỏ chiều ID và tổng hợp đầy đủ theo các chiều còn lại có thể giữ số đếm tổng. Bỏ bớt sự kiện một cách ngẫu nhiên là một thay đổi khác, có thể làm số đếm thiếu nếu không có cơ chế phù hợp.

Không giảm chi phí bằng cách tùy tiện chỉ gửi một phần counter rồi coi kết quả là tổng request thực tế. Nếu dùng sampling, cần hiểu cách tính, sai số và phạm vi dữ liệu.

## 11. Bỏ group-by không sửa dữ liệu đã thu thập

Giả sử metric vẫn được gửi kèm `request_id`, nhưng dashboard chỉ tổng hợp theo `service`. Giao diện trông đơn giản hơn, song những tổ hợp chi tiết vẫn có thể được tiếp nhận và xử lý.

Để giảm cardinality ở nguồn, cần sửa bộ tag mà client hoặc pipeline phát ra. Với các khả năng quản lý tag hoặc số chiều được index, cần kiểm tra rõ phần nào ảnh hưởng dữ liệu tiếp nhận, phần nào ảnh hưởng truy vấn và cách tính mức sử dụng.

Không suy ra rằng “không hiển thị tag” đồng nghĩa “không còn chi phí của tag”. Xác nhận bằng dữ liệu sử dụng của đúng sản phẩm.

Tương tự, lọc chỉ 100 nhóm trên biểu đồ không làm metric phía sau chỉ còn 100 chuỗi.

## 12. Xây ngân sách cardinality cho một metric

Một bản thiết kế nhỏ có thể gồm:

```text
Tên metric và loại dữ liệu:
Câu hỏi vận hành cần trả lời:
Chủ sở hữu:

Các tag được phép:
Tập giá trị hoặc giới hạn dự kiến cho từng tag:
Những chiều có quan hệ với nhau:
Số tổ hợp quan sát được ở dữ liệu đại diện:
Khoảng thời gian đo:

Nguồn tự động thêm metadata:
Loại dữ liệu hoặc kết quả tổng hợp được sinh thêm:
Cách theo dõi mức sử dụng:
Ngưỡng cần xem xét lại:

Nơi lưu chi tiết từng request nếu cần:
Quyền truy cập và thời gian giữ chi tiết:
```

Ngân sách không cần bắt đầu bằng một con số hoàn hảo. Điều quan trọng là có giả định rõ, đo dữ liệu đại diện và xác định ai xử lý khi số tổ hợp vượt dự kiến.

Khi ước lượng, không chỉ lấy số tag. Năm tag có tập giá trị nhỏ có thể ít tổ hợp hơn một tag `request_id` không giới hạn.

## 13. Quy trình sửa metric đang có cardinality cao

### Bước 1: xác định metric và nguồn phát

Kiểm tra metric nào tăng số chiều, thành phần nào thêm tag và thời điểm bắt đầu. Tag có thể đến từ mã ứng dụng, thư viện dùng chung, cấu hình exporter hoặc enrichment.

### Bước 2: xác định câu hỏi cần giữ

Liệt kê những truy vấn và monitor cần tồn tại sau thay đổi. Nếu một nhóm đang dùng dữ liệu per-user, cần hiểu nhu cầu đó trước khi xóa chiều.

### Bước 3: chọn tập tag mới

Ưu tiên các chiều ổn định, hữu hạn và có giá trị vận hành. Chọn nơi phù hợp cho chi tiết được bỏ khỏi metric, hoặc ghi nhận khả năng điều tra sẽ giảm nếu không giữ chi tiết.

### Bước 4: thử trên phạm vi nhỏ

Dùng lab hoặc một nguồn được phép. Kiểm tra metric mới còn đúng tên, đơn vị, loại, số đếm và các chiều quan trọng.

### Bước 5: áp dụng và theo dõi

Xác nhận những nguồn đã nhận cấu hình mới. So sánh số tổ hợp, tài nguyên thu thập, dữ liệu sử dụng và tính đúng của các truy vấn cần giữ.

### Bước 6: giải thích giai đoạn chuyển tiếp

Các chuỗi cũ có thể vẫn nằm trong cửa sổ xem hoặc đánh giá sử dụng. Không kỳ vọng mọi con số giảm ngay khi một deployment được cập nhật.

Ghi mốc thay đổi và phạm vi nguồn đã sửa. Nếu chỉ một phần workload được cập nhật, hệ thống có thể tiếp tục phát tag cũ từ những nguồn còn lại.

## 14. Tình huống: thêm request_id để điều tra lỗi

Một nhóm thêm `request_id` vào mọi metric HTTP vì muốn tìm request lỗi. Sau vài ngày, danh mục chiều tăng mạnh nhưng dashboard tổng chỉ cần service, route và kết quả.

Phương án cần xem xét:

- Loại `request_id` khỏi tập tag của metrics vận hành đó.
- Giữ route theo mẫu và trạng thái theo tập giá trị đã định nghĩa.
- Dùng logs hoặc traces có ID cho điều tra chi tiết, theo chính sách thu thập và quyền phù hợp.
- Xác nhận tổng request và tổng lỗi vẫn được thu thập đúng sau thay đổi.
- Cập nhật những truy vấn đang phụ thuộc chiều request ID.
- Theo dõi mức sử dụng trong khoảng đánh giá phù hợp.

Không chỉ xóa group-by trên dashboard hoặc hash request ID rồi coi vấn đề đã được giải quyết. Hai thay đổi đó không loại số tổ hợp chi tiết theo mục tiêu ở đây.

## 15. Bài tập thực hành tư duy

Trong một khoảng đo có 2.000 request, 200 người dùng và một metric. Giữ cố định host, môi trường, route cùng loại kết quả. Mỗi request có ID riêng và thuộc đúng một người dùng.

Hãy trả lời:

1. Có bao nhiêu tổ hợp nếu không có ID?
2. Nếu chỉ thêm user ID, số tổ hợp là bao nhiêu?
3. Nếu chỉ thêm request ID, số tổ hợp là bao nhiêu?
4. Nếu thêm cả hai, vì sao không tự động là 200 nhân 2.000?
5. Nếu hash mọi ID nhưng vẫn giữ giá trị phân biệt, điều gì thay đổi về cardinality?
6. Nếu bỏ ID khỏi metric, bạn cần giữ dữ liệu nào ở nơi khác để tìm một request cụ thể?
7. Vì sao chưa thể suy ra hóa đơn chỉ từ các kết quả trên?

Tiếp theo, xét tag `error_message` chứa cả mã đơn hàng trong thông báo. Đề xuất một chiều thay thế ổn định và cách giữ chi tiết phục vụ điều tra.

Bài làm đạt yêu cầu khi đếm tổ hợp thực tế, phân biệt mức sử dụng với hóa đơn và nêu rõ đánh đổi khi bỏ chiều chi tiết.

## 16. Tự kiểm tra

1. Cardinality của một tag khác số tổ hợp của metric như thế nào?
2. Vì sao số lần gửi metric không đồng nghĩa số chuỗi?
3. Request ID tác động thế nào tới khả năng tổng hợp counter?
4. Vì sao user ID đã hash vẫn có thể có cardinality cao?
5. Những tên tag nào có thể che giấu định danh động?
6. Bỏ group-by hoặc giới hạn top nhóm trên dashboard có giảm dữ liệu đã thu thập không?
7. Vì sao logs và traces cần được đánh giá chi phí, quyền và độ đầy đủ riêng?
8. Giảm chiều tag khác sampling sự kiện ở điểm nào?
9. Cần kiểm tra gì để biết thay đổi cardinality đã có hiệu quả mà vẫn giữ số liệu đúng?

Hãy trả lời theo câu hỏi vận hành, tổ hợp thực tế, nguồn phát và dữ liệu chi tiết cần giữ. Một metric được thiết kế tốt tập trung vào những chiều giúp ra quyết định và để định danh từng lần xử lý ở nơi phù hợp với mục đích điều tra.
