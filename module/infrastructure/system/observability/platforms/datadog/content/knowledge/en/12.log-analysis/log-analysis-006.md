# Phát hiện mẫu log lặp lại bằng Patterns

Trong một sự cố, hàng nghìn logs có thể chỉ lặp vài loại thông điệp với request ID, địa chỉ hoặc thời lượng khác nhau. Đọc từng dòng làm mất thời gian và khó nhận ra nhóm chiếm nhiều dữ liệu. Patterns giúp tổ chức những bản ghi có cấu trúc thông điệp tương tự thành nhóm để người điều tra chọn nơi xem sâu.

Một nhóm lớn có thể phản ánh lỗi phổ biến, một vòng retry, log quá chi tiết hoặc dữ liệu được chuyển tiếp lặp. Một nhóm mới có thể do deploy đổi câu chữ chứ chưa chắc là lỗi mới. Vì vậy, cần dùng Patterns cùng phạm vi, thời gian, log đại diện và các tín hiệu khác.

Bài học hướng dẫn dùng khả năng Patterns trong Datadog để giảm lượng nội dung cần đọc, đồng thời giữ đúng giới hạn của một phép nhóm theo thông điệp.

## 1. Patterns giúp nhìn cấu trúc lặp

Giả sử có các message tổng hợp:

```text
Request lab-001 to payment timed out after 2000 ms
Request lab-002 to payment timed out after 2100 ms
Request lab-003 to payment timed out after 2000 ms
```

Về ý nghĩa quan sát, chúng có cùng khung và khác một số giá trị. Có thể mô tả mẫu khái niệm:

```text
Request <request_id> to payment timed out after <duration_ms> ms
```

Ký hiệu trong dấu `<...>` là cách bài học mô tả phần thay đổi, không phải cú pháp query hoặc cam kết về ký hiệu mà giao diện sử dụng.

Patterns tự nhóm theo khả năng phân tích của tính năng. Kết quả thật có thể tách hoặc gộp khác một ví dụ trên giấy, vì thuật toán nhìn nội dung, dữ liệu và phạm vi hiện có.

### 1.1. Nhóm cấu trúc không phải nhóm nguyên nhân

Nhiều request có cùng message timeout có thể do:

- Phụ thuộc phản hồi chậm.
- Giới hạn connection pool ở phía gọi.
- Mạng hoặc proxy gặp vấn đề.
- Timeout cấu hình quá ngắn.
- Retry tạo nhiều thông điệp cho cùng request.

Patterns cho biết điều gì đang được ghi lặp, chưa đủ để chọn một nguyên nhân trong các giả thuyết đó.

### 1.2. Nhóm không phải khử trùng

Nếu một bản ghi bị gửi hai lần, cả hai có thể nằm cùng pattern. Việc gộp hiển thị không tự xóa bản sao hoặc bảo đảm count là số sự kiện duy nhất.

Cần phân biệt những sự kiện khác nhau có cùng cấu trúc với bản sao của cùng một sự kiện.

## 2. Đặt câu hỏi trước khi mở Patterns

Một số câu hỏi phù hợp:

| Câu hỏi | Điều Patterns có thể giúp |
| --- | --- |
| Những loại message nào lặp nhiều trong service này? | Nhận diện các nhóm nội dung chính |
| Lỗi nào chiếm nhiều logs trong khoảng sự cố? | Chọn nhóm để mở chi tiết |
| Sau deploy có khung thông điệp khác không? | So mẫu trong phạm vi thời gian có kiểm soát |
| Vì sao khối lượng logs tăng? | Tìm một message lặp hoặc một vòng lỗi nổi bật |
| Các dòng timeout khác nhau chủ yếu ở ID hay có nhiều dạng lỗi? | Giảm nhu cầu đọc từng dòng |

Các câu hỏi như “toàn bộ request có tỷ lệ lỗi bao nhiêu?” hoặc “nguyên nhân gốc chính xác là gì?” cần thêm hợp đồng và dữ liệu khác. Patterns có thể dẫn đường nhưng không tự cung cấp mẫu số hoặc bằng chứng nhân quả đầy đủ.

## 3. Tập dữ liệu đầu vào quyết định kết quả

Patterns phân tích tập logs thuộc query và phạm vi mà tính năng có thể truy cập. Nó không tự nhìn toàn bộ mọi logs từng được ứng dụng tạo.

Cần xác định:

- Organization/site đang xem.
- Service, môi trường và nguồn đã lọc.
- Khoảng thời gian theo timestamp chính thức.
- Dataset/index hoặc phạm vi truy vấn nếu có.
- Quyền và các chính sách dữ liệu liên quan.
- Sampling, giới hạn truy vấn/hiển thị hoặc lựa chọn dữ liệu nếu được cung cấp.

Một nguồn chỉ giữ log lỗi sẽ cho tập patterns khác nguồn giữ mọi hoạt động. Không diễn giải tỷ trọng patterns trong tập lỗi như tỷ trọng mọi request.

### Query khởi đầu

Ví dụ:

```text
service:checkout-api env:prod
```

Nếu câu hỏi chỉ tập trung logs được nhận diện là error:

```text
service:checkout-api env:prod status:error
```

Trạng thái phải được pipeline nhận diện đúng. Nếu ứng dụng ghi lỗi thật ở mức WARN hoặc một field chưa remap, filter error có thể bỏ sót dữ liệu cần điều tra.

Đừng mở rộng mọi service ngay từ đầu nếu chỉ một workload là phạm vi sự cố. Những message giống nhau từ nhiều công nghệ có thể tạo bối cảnh khó đọc.

## 4. Quy trình dùng Patterns

```mermaid
flowchart LR
    Q[Chọn câu hỏi và phạm vi] --> P[Mở góc nhìn Patterns]
    P --> R[Xem các nhóm và tần suất theo khả năng hiển thị]
    R --> S[Mở logs đại diện của một nhóm]
    S --> C[So thuộc tính, thời gian và nguồn]
    C --> H[Đặt giả thuyết cần kiểm tra]
    H --> T[Đối chiếu metrics, traces và thay đổi]
```

### Bước 1: giữ cửa sổ đủ tập trung

Chọn khoảng bao gồm triệu chứng và một phần bối cảnh trước đó. Cửa sổ quá dài có thể trộn nhiều deploy hoặc các loại traffic khác nhau.

Ghi mốc thời gian để khi chuyển qua logs chi tiết hoặc tín hiệu khác, phạm vi vẫn tương đương.

### Bước 2: xem những nhóm được tạo

Các khả năng hiển thị có thể cung cấp thông tin như nội dung mẫu, tần suất hoặc ngữ cảnh liên quan. Đọc ý nghĩa của con số và phạm vi hiện tại, không mặc định mọi dòng đã được liệt kê đầy đủ trên màn hình.

Nhóm có nhiều logs là một ứng viên ưu tiên, không tự là nhóm gây ảnh hưởng người dùng lớn nhất.

### Bước 3: mở bản ghi đại diện

Đọc nhiều hơn một log nếu cần. So các trường như service, route, dependency, error type, retry/attempt, version và tài nguyên theo dữ liệu thực tế.

Một mẫu có thể làm mờ những giá trị thay đổi mà chúng lại quan trọng về ngữ nghĩa. Đừng chỉ đọc phần khung rồi bỏ qua thuộc tính nguồn.

### Bước 4: chuyển về query cụ thể

Dùng thao tác drill-down hoặc bộ lọc do công cụ hỗ trợ, sau đó xem query được áp dụng. Không sao chép mẫu khái niệm có placeholder rồi coi đó là regex hoặc cú pháp tìm kiếm hợp lệ.

Lưu lại phạm vi cùng những điều kiện đã dùng để người khác tái hiện.

### Bước 5: đối chiếu bằng chứng

Metrics giúp đo quy mô traffic/lỗi/độ trễ. Traces giúp xem đường thực thi. Sự kiện thay đổi cung cấp mốc deploy/cấu hình. Patterns chọn nhóm logs để đọc trong bức tranh này.

## 5. Ví dụ nhóm logs tổng hợp

Giả sử có tám message:

```text
1. Request lab-001 to payment timed out after 2000 ms
2. Request lab-002 to payment timed out after 2100 ms
3. Request lab-003 to payment timed out after 2000 ms
4. Database connection to db-a refused
5. Database connection to db-b refused
6. Checkout completed for request lab-004 in 120 ms
7. Checkout completed for request lab-005 in 140 ms
8. Unsupported synthetic payload format
```

Một cách nhóm khái niệm có thể là:

| Mẫu | Số message trong ví dụ | Hướng đọc tiếp |
| --- | --- | --- |
| Request tới payment timeout | 3 | Xem dependency, timeout và retry |
| Database connection refused | 2 | Xem đích kết nối và phạm vi tài nguyên |
| Checkout completed | 2 | Xem loại request và thời lượng |
| Unsupported payload | 1 | Xem trường hợp hiếm có quan trọng không |

Kết quả này giải thích mục tiêu của việc nhóm. Công cụ thực tế có thể tạo ranh giới khác, nên người học cần kiểm tra các bản ghi bên trong từng pattern.

### 5.1. Mẫu phổ biến và mẫu hiếm đều có thể cần chú ý

Ba timeout có thể là nhiều request lỗi hoặc retry của một request. Một unsupported payload duy nhất có thể là sự kiện hiếm nhưng nghiêm trọng trong một chức năng quan trọng.

Không loại mọi nhóm ít bản ghi khỏi cuộc điều tra chỉ vì chúng nằm cuối bảng tần suất.

### 5.2. Giá trị bị tổng quát hóa có thể phân biệt hai tình huống

Một token động có thể là duration, mã lỗi hoặc tên phụ thuộc. Nếu việc nhóm làm chúng trông tương tự, hãy dùng thuộc tính có cấu trúc để tách theo chiều quan trọng.

Ví dụ, có thể cần group/filter thêm theo `error_type` hoặc dependency thay vì cố đọc sự khác biệt chỉ trong message.

## 6. Tần suất, tỷ trọng và lưu lượng không cùng nghĩa

### 6.1. Count pattern là count của tập bản ghi phù hợp

Nếu một request tạo năm dòng retry, pattern có thể có năm logs. Không gọi đó là năm request lỗi nếu hợp đồng không nói vậy.

Nếu nguồn bị chuyển tiếp lặp, count tăng còn có thể phản ánh đường thu chứ không phải hoạt động ứng dụng.

### 6.2. Tỷ trọng trong logs không tự là error rate request

Có thể tính một tỷ trọng khái niệm:

```text
pattern_log_share =
    logs_of_this_pattern / all_logs_in_the_same_query_population
```

Tỷ trọng đó chỉ mô tả tập logs. Nếu muốn tỷ lệ request gặp lỗi, cần tử số/mẫu số cùng đơn vị request và nguồn đủ đại diện.

Nếu giao diện hiển thị phần trăm, cần hiểu mẫu số cùng phạm vi mà nó sử dụng. Không tự lấy tổng các patterns đang hiển thị trong một danh sách giới hạn làm toàn bộ quần thể.

### 6.3. Khối lượng tăng cùng traffic chưa chắc bất thường

Một pattern tăng từ 100 lên 300 logs trong khi traffic tăng tương ứng có thể phản ánh tải hợp lệ. Cũng có thể một thay đổi logging khiến mỗi request phát ba lần nhiều dòng hơn.

Đối chiếu request count, schema và logging level để phân biệt. Message lặp nhiều là dấu hiệu cần giải thích, không tự là bằng chứng lỗi tăng.

## 7. So sánh trước và sau thay đổi

Có thể dùng Patterns để đọc các giai đoạn, nhưng cần giữ điều kiện so sánh:

| Yếu tố | Vì sao cần giữ rõ? |
| --- | --- |
| Query/service/env | Tránh so hai tập nguồn khác nhau |
| Cửa sổ và độ dài | Count của 5 phút không trực tiếp so với 1 giờ |
| Traffic/loại request | Mức hoạt động và phân bố công việc có thể đổi |
| Phiên bản/pipeline | Message hoặc field có thể được viết lại |
| Chính sách dữ liệu | Sampling/indexing có thể thay tập còn thấy |
| Metadata | Đổi service/source có thể đưa log sang nhóm khác |

### 7.1. Mẫu mới không tự là lỗi mới

Một deployment đổi message từ “Payment failed” thành “Payment authorization failed” có thể tạo mẫu khác mà hành vi không thay đổi.

Một source mới bắt đầu gửi hoặc pipeline parse message theo cách khác cũng có thể làm cấu trúc nhóm đổi. Ghi mốc thay đổi trước khi kết luận.

### 7.2. Mẫu biến mất không tự là phục hồi

Có thể do rule lọc mới, logging level đổi, source dừng hoặc dữ liệu không còn trong phạm vi query. Xác nhận bằng traffic, lỗi, độ trễ và sức khỏe đường thu.

Một pattern không còn hiển thị trong một cửa sổ không chứng minh nó chưa từng tồn tại ở lịch sử ngoài cửa sổ đó.

## 8. Chất lượng message ảnh hưởng chất lượng nhóm

### 8.1. Khung thông điệp ổn định

Một thông điệp có mốc sự kiện rõ và giá trị động ở thuộc tính giúp đọc dễ hơn:

```json
{
  "service": "checkout-api",
  "env": "lab",
  "event_name": "payment_attempt_timed_out",
  "dependency": "payment-gateway",
  "duration_ms": 2000,
  "request_id": "lab-demo-001",
  "message": "Payment attempt timed out"
}
```

Các trường phải được parse theo pipeline thực tế. Một message ổn định không thay thế thuộc tính chi tiết; hai phần bổ sung cho nhau.

### 8.2. Raw JSON trong message

Nếu một envelope hoặc JSON lồng chưa được parse, công cụ có thể nhìn một chuỗi nhiều phần động thay vì các field mong muốn. Kiểm tra lớp message và pipeline trước khi cố giải thích pattern khó hiểu.

### 8.3. Stack trace và nhiều dòng

Một stack trace bị chia thành nhiều bản ghi có thể tạo nhiều patterns cho cùng một lỗi. Một quy tắc nhiều dòng quá rộng có thể gộp những sự kiện không cùng ngữ cảnh.

Ranh giới log cần đúng trước khi count pattern được dùng cho quyết định.

## 9. Patterns không phải cơ chế che dữ liệu

Việc giao diện tổng quát hóa một phần message không chứng minh giá trị gốc đã được xóa hoặc không còn truy cập. Khi mở log đại diện, nội dung nguồn có thể vẫn tồn tại theo chính sách dữ liệu.

Không gửi token, mật khẩu hoặc thông tin thật chỉ vì hy vọng nó sẽ được thay bằng placeholder trong pattern. Giảm dữ liệu từ nguồn hoặc dùng bước che/lọc được thiết kế và kiểm chứng tại ranh giới phù hợp.

Khi chia sẻ một mẫu hay ảnh chụp, kiểm tra cả giá trị cố định trong message. Một chuỗi nhạy cảm xuất hiện giống nhau ở nhiều dòng có thể bị xem là phần khung chứ không phải tham số động.

## 10. Phân biệt lặp nghiệp vụ, retry và bản ghi trùng

| Hiện tượng | Bằng chứng cần tìm |
| --- | --- |
| Nhiều thao tác độc lập cùng gặp lỗi | Request/job ID khác, đơn vị sự kiện đúng |
| Một thao tác retry nhiều lần | Chung ngữ cảnh, attempt hoặc trace thể hiện nhiều lần gọi |
| Cùng log bị forward nhiều lần | Nội dung/ID sự kiện và nguồn chuyển có dấu hiệu lặp |
| Ứng dụng ghi cùng lỗi ở nhiều lớp | Stack/log context và vị trí logging khác nhau |
| Collector tự tạo vòng lỗi | Nguồn log thuộc thành phần thu, khối lượng và cấu hình liên quan |

Không có một dấu hiệu đơn lẻ luôn đủ để phân loại. Hai message giống nhau có thể là hai sự kiện thật; hai message khác metadata cũng có thể là hai bản sao của một sự kiện.

Dùng log đại diện, dữ liệu nguồn, trace và bản đồ đường thu để kiểm tra giả thuyết.

## 11. Ví dụ điều tra pattern timeout tăng

### Quan sát

Trong khoảng sự cố, một pattern “payment timeout” chiếm nhiều logs của checkout hơn baseline.

### Câu hỏi tiếp theo

1. Traffic checkout có tăng không?
2. Mỗi request đang retry nhiều hơn hay số request độc lập tăng lỗi?
3. Pattern có tập trung ở một version, region hoặc instance không?
4. Có thay đổi timeout, pool, tuyến mạng hoặc dependency không?
5. Sampling, logging level hoặc tuyến forwarding có đổi không?

### Thu hẹp

Chọn đúng nhóm và mở nhiều bản ghi. So dependency, error type, attempt, thời lượng và metadata. Dùng trace nếu có liên kết hợp lệ để xem request chờ ở đâu.

### Kiểm chứng

Metrics đo quy mô lỗi/độ trễ; traces thể hiện cơ chế; logs cho chi tiết. Sau thay đổi theo quy trình, xác nhận traffic vẫn có và các tín hiệu phục hồi phù hợp.

Kết luận nên nói rõ dữ liệu ủng hộ gì. “Pattern timeout tăng” là quan sát; “dịch vụ thanh toán là nguyên nhân gốc” cần bằng chứng sâu hơn.

## 12. Làm việc với tập patterns lớn

Khi số nhóm nhiều:

- Thu hẹp service/env trước.
- Chọn một khoảng gắn với triệu chứng.
- Tách nguồn hoặc mức độ khi đúng câu hỏi.
- Dùng field có cấu trúc để phân biệt loại sự kiện.
- Xem cả nhóm tần suất cao và nhóm hiếm có mức ảnh hưởng lớn.
- Ghi lại query khi drill-down thêm điều kiện.

Không thay message ứng dụng chỉ để làm số pattern ít đi nếu việc đó xóa thông tin quan trọng. Có thể giữ khung ổn định và đưa chi tiết vào thuộc tính được thiết kế.

Giới hạn hiển thị hoặc query không tự làm biến mất dữ liệu nền. Nếu cần báo cáo tổng, dùng phép phân tích và phạm vi phù hợp, không cộng những nhóm đang thấy bằng mắt.

## 13. Một ghi chép điều tra bằng Patterns

Có thể dùng mẫu ngắn:

```text
Câu hỏi: vì sao logs lỗi checkout tăng?
Phạm vi: organization, service/env, dataset và thời gian
Pattern quan sát: mô tả khung message
Tần suất/tỷ trọng: số liệu cùng nghĩa và mẫu số đã biết
Log đại diện: các bản ghi tổng hợp hoặc được phép chia sẻ
Chiều khác biệt: version/region/dependency/attempt nếu có
Giả thuyết: nguyên nhân cần kiểm tra
Bằng chứng bổ sung: metrics, traces, thay đổi
Giới hạn: sampling, dữ liệu thiếu, đơn vị log/request, khung message đổi
Bước tiếp theo: kiểm tra cụ thể hoặc xác nhận phục hồi
```

Mẫu giúp tránh biến một hình ảnh nhóm message thành kết luận quá chắc chắn.

## 14. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Pattern lớn nhất được coi là nguyên nhân | Nhầm triệu chứng với cơ chế | Đọc log đại diện và đối chiếu tín hiệu khác |
| Count logs được gọi là count request | Retry/nhiều dòng làm sai quy mô | Xác định đơn vị quan sát |
| Grouping được coi là dedup | Không phát hiện thu trùng | Kiểm tra nguồn và ID/ngữ cảnh sự kiện |
| Mẫu mới được coi là lỗi mới | Bỏ qua thay đổi câu chữ/schema | So deployment và pipeline |
| Mẫu biến mất được coi là phục hồi | Có thể mất dữ liệu hoặc đổi filter | Xác nhận traffic cùng sức khỏe đường thu |
| Bỏ mọi nhóm hiếm | Có thể bỏ lỗi nghiêm trọng | Ưu tiên theo ảnh hưởng và ngữ nghĩa |
| Dùng placeholder như query | Tìm kiếm không tương đương | Dùng drill-down/cú pháp thực tế và kiểm tra filter |
| Tin rằng Patterns đã che dữ liệu | Có thể vẫn giữ nội dung gốc | Xử lý dữ liệu nhạy cảm ở đúng ranh giới |
| So hai cửa sổ không tương đương | Nhầm biến động tải với bất thường | Giữ scope và baseline rõ |

## 15. Bài thực hành tìm mẫu lặp

Trong tập logs lab hoặc dữ liệu được phép:

1. Chọn câu hỏi, service/env và thời gian cụ thể.
2. Tạo hoặc chọn một số message tổng hợp có khung lặp và giá trị động.
3. Mở Patterns theo khả năng tài khoản.
4. Ghi các nhóm được tạo và so với nhóm khái niệm dự kiến.
5. Mở ít nhất hai log đại diện của một nhóm.
6. Chỉ ra giá trị động nào quan trọng cho ngữ nghĩa và field nào giúp tách rõ hơn.
7. Giải thích count pattern đang đo gì và vì sao chưa tự là tỷ lệ lỗi request.
8. Kiểm tra một giả thuyết retry hoặc thu trùng bằng ngữ cảnh nguồn.
9. So một khoảng baseline phù hợp, ghi những điều có thể làm mẫu thay đổi.
10. Viết một kết luận có quan sát, bằng chứng bổ sung và giới hạn.

Bài học đạt yêu cầu khi người học dùng Patterns để giảm lượng logs phải đọc mà vẫn giữ được khác biệt quan trọng giữa các bản ghi. Những nhóm message lặp trở thành điểm vào của cuộc điều tra trong Datadog, còn mức ảnh hưởng và nguyên nhân được xác nhận bằng hợp đồng dữ liệu cùng các tín hiệu liên quan.