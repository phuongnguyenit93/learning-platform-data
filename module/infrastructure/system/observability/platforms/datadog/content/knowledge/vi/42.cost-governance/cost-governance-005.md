# Cardinality Explorer và kiểm soát tags làm tăng số chuỗi

Sau một lần phát hành, biểu đồ nghiệp vụ vẫn có số yêu cầu gần như cũ nhưng usage custom metrics tăng mạnh. Tên metric không thay đổi. Điều thay đổi là tag `route`: trước đây chứa loại endpoint, nay chứa cả mã đơn hàng trong đường dẫn. Một tên metric đang tạo ra nhiều bộ định danh hơn, dù người xem dashboard chỉ thấy một đường tổng.

Bài học trong chương **Chi phí và quản trị** này trình bày cách điều tra tình huống đó bằng **Custom Metrics Tags Cardinality Explorer** của Datadog. Người học sẽ phân biệt số giá trị tag với số chuỗi, tìm nguồn sinh chiều dữ liệu không kiểm soát, đánh giá tác động của việc bỏ tag và xác minh các câu hỏi vận hành vẫn được trả lời.

Trọng tâm là custom metrics. Logs và APM traces có thể cung cấp bằng chứng chi tiết để hỗ trợ điều tra, nhưng chính sách tags của metric cần được đánh giá theo ngữ nghĩa và usage của Metrics. Các số liệu, tên dịch vụ, endpoint và ngưỡng trong ví dụ đều là giả định phục vụ học tập, không phải cấu hình mặc định hoặc dự báo hóa đơn.

## 1. Bắt đầu từ câu hỏi: số chuỗi đang tăng ở đâu?

Một đợt tăng usage có thể đến từ nhiều thay đổi:

| Thay đổi giả định | Điều cần kiểm tra |
|---|---|
| Có thêm dịch vụ | Tên metric và bộ tags mới có đúng thiết kế không? |
| Có thêm vùng chạy | Các tổ hợp mới có phản ánh hạ tầng thật không? |
| Gắn mã giao dịch vào tag | Mỗi giao dịch có đang tạo bộ định danh riêng không? |
| Gắn URL đầy đủ | Tham số hoặc mã đối tượng có làm giá trị gần như không lặp không? |
| Đổi cách đặt tên host | Các nguồn cũ và mới có bị nhận thành thực thể khác nhau không? |
| Tạo tên metric động | Định danh đã bị đưa vào tên metric thay vì một chiều có kiểm soát chưa? |

Không phải mọi tăng trưởng đều là lỗi. Khi tổ chức mở thêm vùng, một số chuỗi mới là cái giá hợp lý để phân biệt hành vi giữa các vùng. Khi mỗi lần gọi tạo một giá trị tag khác nhau nhưng không có truy vấn nào cần chiều đó, cần xem lại cách đo.

Vì vậy, mục tiêu điều tra nên gồm hai phần:

> Giải thích được nguồn tạo chuỗi mới và xác định các chiều cần giữ để đội vận hành tiếp tục phát hiện, khoanh vùng và điều tra sự cố.

Nếu chỉ đặt mục tiêu làm con số nhỏ đi, đội có thể xóa luôn chiều cần cho cảnh báo. Nếu chỉ chấp nhận mọi tag vì “có thể sẽ hữu ích”, dữ liệu có thể tăng mà không có người chịu trách nhiệm về giá trị sử dụng.

Một phiếu điều tra ngắn nên có: metric nào, thời điểm bắt đầu tăng, đơn vị đang xem, dịch vụ sở hữu, thay đổi gần thời điểm đó và câu hỏi vận hành phải bảo vệ.

## 2. Tên metric, giá trị tag, chuỗi và điểm đo là bốn khái niệm khác nhau

Xét mô tả sau:

```text
Tên metric: checkout.queue.depth
Tags: env:lab, region:region-a, queue:payment
Các giá trị đo liên tiếp: 4, 6, 3, 8
```

Trong mô hình đơn giản này, các giá trị 4, 6, 3 và 8 là bốn điểm theo thời gian trên cùng một bộ định danh. Việc giá trị đo thay đổi không tự tạo ra bốn bộ tags.

Có thể tách các khái niệm bằng bảng:

| Khái niệm | Ví dụ | Câu hỏi tương ứng |
|---|---|---|
| Tên metric | `checkout.queue.depth` | Đang đo đại lượng nào? |
| Tag key | `region` | Dùng chiều nào để phân biệt? |
| Tag value | `region-a` | Một giá trị cụ thể của chiều đó là gì? |
| Tổ hợp tags | lab / region-a / payment | Bộ định danh nào thực sự xuất hiện? |
| Điểm đo | Giá trị 6 tại thời điểm T | Đại lượng có giá trị bao nhiêu lúc đó? |

Trong mô hình tính phí theo cardinality, Datadog xác định custom metric bằng tên metric cùng các giá trị tags, gồm cả host. Usage tháng sử dụng trung bình số chuỗi phân biệt theo giờ; cách đếm còn phụ thuộc metric type và cấu hình. Vì vậy, một tên metric có thể tương ứng nhiều custom metrics. [Tài liệu Custom Metrics Billing](https://docs.datadoghq.com/account_management/billing/custom_metrics/).

Khi ghi bằng chứng, cần nêu đầy đủ chiều đã được xét. Nếu bài tính chỉ gồm `env` và `region`, phải nói rằng host cùng mọi chiều khác đang được bỏ qua hoặc cố định. Nếu không, người đọc có thể coi số trong ví dụ là usage đầy đủ.

Cũng cần phân biệt tên tag có nhiều giá trị với dữ liệu mang nhiều thông tin. Một `request_id` duy nhất giúp nhận diện một yêu cầu, nhưng nếu công việc chỉ là tính tổng lỗi theo vùng thì phần nhận diện đó không đóng góp cho phép tổng hợp đang cần.

## 3. Đếm các tổ hợp xuất hiện, không nhân mọi số đếm một cách máy móc

Bộ dữ liệu giả định dưới đây chỉ xét một tên metric và hai chiều; mọi thuộc tính khác được giữ cố định:

| Điểm gửi | `env` | `region` | Giá trị count trong ví dụ |
|---|---|---|---:|
| A | lab | region-a | 1 |
| B | lab | region-a | 1 |
| C | prod | region-a | 1 |
| D | prod | region-b | 1 |

Có hai giá trị `env`, hai giá trị `region`, nhưng chỉ ba bộ định danh:

```text
lab, region-a
prod, region-a
prod, region-b
```

Điểm B có cùng bộ định danh với A. Không có tổ hợp lab/region-b trong tập này. Vì vậy, phép tính 2 × 2 = 4 chỉ mô tả số kết hợp trong mô hình tích đầy đủ, không phải số tổ hợp thực sự quan sát.

Với một tập quan sát S, có thể mô tả phép đếm của bài tập:

```text
Khóa quan sát = tên metric + bộ tags được xét
Số chuỗi trong mô hình = số khóa phân biệt xuất hiện trong S
```

Đây là mô hình để hiểu tổ hợp, không phải triển khai thuật toán tính phí của Datadog.

Nếu thêm `outcome` có hai giá trị, số tổ hợp có thể tăng khi cùng môi trường và vùng xuất hiện nhiều kết quả. Nhưng mức tăng phụ thuộc dữ liệu thực tế. Nếu trong một nhóm chỉ có success, không thể tự điền thêm failed vào dữ liệu.

Phép nhân có ích để dự báo tình huống xấu hoặc thiết kế một miền giá trị, với điều kiện ghi rõ giả định “mọi tổ hợp đều xuất hiện”. Để đánh giá một metric đang có, cần ưu tiên quan sát và ước lượng dựa trên tập dữ liệu thực.

## 4. Một tag có nhiều giá trị chưa chắc là tag nên bỏ đầu tiên

Hãy xét bộ tags giả định sau:

| Host | Instance ID | Mã yêu cầu |
|---|---|---|
| host-a | instance-a | req-001 |
| host-a | instance-a | req-002 |
| host-b | instance-b | req-003 |
| host-b | instance-b | req-004 |

Trong phạm vi này, host và instance có quan hệ một-một. Bỏ `instance_id` nhưng vẫn giữ `host` và `request_id` không làm hai yêu cầu khác nhau gộp thành một bộ. Bỏ `request_id` lại có thể làm hai dòng của host-a gộp vào cùng khóa của mô hình.

Ví dụ cho thấy cần phân biệt:

- **Số giá trị của tag:** một phép đếm theo từng key.
- **Tác động khi bỏ tag:** mức thay đổi của toàn bộ tập tổ hợp.
- **Giá trị điều tra của tag:** câu hỏi nào còn hoặc mất khả năng trả lời.

Ba đánh giá này có thể đưa ra ba thứ tự ưu tiên khác nhau.

Để suy luận tác động, hãy chọn một tag rồi hình dung phép chiếu dữ liệu sang các chiều còn lại. Các dòng chỉ khác nhau ở tag bị bỏ sẽ có cùng khóa sau phép chiếu. Nếu mọi dòng vẫn khác nhau bởi một tag khác, số khóa có thể không giảm.

Điều đó cũng giải thích vì sao việc bỏ từng tag riêng lẻ có thể không phản ánh tác động của một nhóm thay đổi. Hai tag cùng mã hóa một định danh có thể cần được xem như một nhóm phụ thuộc.

Tuy nhiên, phép chiếu chỉ xử lý định danh. Cách kết hợp giá trị đo sau khi bỏ chiều còn phụ thuộc loại metric và ý nghĩa của nó. Không được dùng kết quả đếm khóa làm bằng chứng rằng giá trị tổng hợp đã đúng; phần này cần được kiểm tra riêng.

## 5. Phân biệt tập giá trị ổn định và tập giá trị liên tục thay mới

Hai tags cùng có 100 giá trị trong một giờ có thể có hành vi rất khác:

| Tag giả định | Giờ đầu | Giờ tiếp theo | Điều cần hiểu |
|---|---|---|---|
| `store_group` | 100 nhóm đã biết | Vẫn 100 nhóm đó | Miền giá trị ổn định |
| `task_instance` | 100 tác vụ tạm | 100 tác vụ mới | Tập giá trị thay đổi liên tục |
| `request_id` | Mỗi yêu cầu một mã | Tiếp tục phát sinh mã mới | Miền phụ thuộc lượng yêu cầu |
| `release` | Một số bản phát hành | Có giá trị mới lúc rollout | Tăng theo sự kiện phát hành |

Không cần kết luận mọi tag động phải bị xóa. Tác vụ tạm có thể là đối tượng cần điều tra. Nhưng chính sách cần nói rõ vì sao theo dõi ở cấp tác vụ, trong bao lâu và ở telemetry nào.

Một câu hỏi hữu ích là:

> Nếu chạy hệ thống thêm một tuần với cùng quy mô nghiệp vụ, tập giá trị của tag này có tiếp tục mở rộng theo từng sự kiện không?

Nếu có, hãy kiểm tra tag đang mô tả một nhóm dùng để tổng hợp hay một định danh từng lần xảy ra.

Một phép biến đổi hình thức cũng chưa giải quyết được cardinality. Nếu mỗi mã yêu cầu được băm thành một giá trị khác, số giá trị phân biệt về cơ bản vẫn giữ. Đổi cách viết định danh không đồng nghĩa giảm số nhóm.

Tương tự, cắt bớt chuỗi một cách tùy ý có thể làm các đối tượng khác nhau trùng tên mà không tạo ra nhóm có ý nghĩa. Nếu muốn gom nhóm, cần đặt quy tắc dựa trên câu hỏi vận hành, chẳng hạn loại endpoint, nhóm kết quả hoặc lớp khách hàng đã được định nghĩa.

## 6. Chọn một ứng viên trong Metrics Catalog rồi mở Cardinality Explorer

Metrics Catalog cung cấp bảng metric, bảng chi tiết và **Custom Metrics Tags Cardinality Explorer** để tìm tag keys liên quan tới cardinality lớn hoặc tăng đột biến. Có thể dùng số lượng giá trị trong bảng tags để hiểu cấu trúc nguồn phát; cần phân biệt tags được gửi ban đầu và tags còn được cấu hình để truy vấn. [Tài liệu Metrics Catalog](https://docs.datadoghq.com/metrics/catalog/).

Quy trình đề xuất cho người học:

1. Chọn đúng tổ chức và metric cần điều tra.
2. Ghi cửa sổ thời gian cùng đơn vị usage trên màn hình.
3. Xác định thời điểm tăng và những tag đáng chú ý.
4. Xem cấu trúc một vài giá trị mẫu đã được xử lý phù hợp.
5. Viết giả thuyết về nguồn tạo giá trị.
6. Đối chiếu với thay đổi ứng dụng hoặc hạ tầng.
7. Lập phương án kiểm soát và bộ truy vấn cần bảo vệ.

Đây là trình tự suy luận, không yêu cầu tên nút hoặc vị trí giao diện luôn giữ nguyên.

Một ghi chú đủ cụ thể có thể viết:

```text
Metric: checkout.requests
Hiện tượng: số tổ hợp tăng sau đợt phát hành T
Tag đáng điều tra: route
Dạng giá trị mới: /orders/<mã đơn>/confirm
Giả thuyết: nơi phát metric dùng đường dẫn thực tế
thay cho tên route đã chuẩn hóa
Bằng chứng tiếp theo: kiểm tra nguồn tạo tag và một tập mẫu nhỏ
```

Đừng đổi “giả thuyết” thành “nguyên nhân” chỉ vì hai biểu đồ tăng cùng lúc. Một rollout có thể đồng thời tăng số replica và thay cách gắn tags. Cần tìm thay đổi có quan hệ trực tiếp với bộ định danh.

Nếu không nhìn thấy chức năng mong đợi, xác minh loại metric, quyền và trải nghiệm của tổ chức trước. Không cần thay đổi cấu hình để hoàn thành bước đọc và lập giả thuyết.

## 7. Từ tag nghi vấn đến nguyên nhân có thể kiểm chứng

Một bảng cardinality chỉ ra nơi nên nhìn kỹ. Để xác định nguyên nhân, cần nối dữ liệu quan sát với nơi phát metric.

Có thể dùng chuỗi bằng chứng sau:

```mermaid
flowchart LR
    A[Metric có số chuỗi tăng] --> B[Tag và dạng giá trị đáng chú ý]
    B --> C[Nguồn tạo tag]
    C --> D[Thay đổi mã hoặc cấu hình]
    D --> E[Thử nghiệm có kiểm soát]
    E --> F[Usage và truy vấn sau thay đổi]
```

Trong ví dụ `route`, các bằng chứng có thể là:

| Quan sát | Ý nghĩa có thể rút ra |
|---|---|
| Giá trị chứa nhiều mã đơn hàng khác nhau | Tag đang mang định danh đối tượng |
| Mã phát metric lấy trực tiếp request path | Có cơ chế cụ thể tạo tập giá trị rộng |
| Phiên bản trước dùng route template | Có thay đổi phù hợp với thời điểm tăng |
| Dữ liệu thử sau chuẩn hóa còn một số route đã biết | Giả thuyết có kết quả kiểm chứng trong phạm vi thử |
| Truy vấn theo loại endpoint vẫn trả đúng kết quả | Cách biểu diễn mới còn đáp ứng nhu cầu đã chọn |

Chỉ từng dòng riêng lẻ có thể chưa đủ. Nối được chúng giúp giải thích vì sao thay đổi tạo tác động.

Nếu metric đến từ nhiều nguồn, cần tách nguồn trong quan sát. Một dịch vụ đã sửa không bảo đảm worker hoặc thư viện khác cũng sửa. Một bảng tổng có thể che việc nguồn cũ vẫn tiếp tục phát tag không kiểm soát.

Nếu chưa xác minh được nguồn, ghi rõ phần thiếu:

> Chưa xác định liệu tag được gắn trong ứng dụng, thư viện hoặc collector. Chưa đề xuất loại bỏ trên toàn bộ namespace.

Việc ghi giới hạn như vậy giúp tránh sửa quá rộng. Nó cũng chỉ ra bước tiếp theo cụ thể, thay vì kéo dài điều tra chỉ bằng cách mở thêm biểu đồ.

## 8. Chuẩn hóa giá trị theo nhóm có ý nghĩa

Một hướng xử lý tại nguồn là thay giá trị gần như mỗi sự kiện một khác bằng một nhóm ổn định, nếu nhóm đó phục vụ câu hỏi vận hành.

Ví dụ thiết kế:

| Giá trị thô giả định | Giá trị nhóm dự kiến | Điều vẫn có thể hỏi |
|---|---|---|
| `/orders/ORD-101/confirm` | `/orders/{order_id}/confirm` | Loại thao tác confirm có tăng lỗi không? |
| `/orders/ORD-102/confirm` | `/orders/{order_id}/confirm` | Cùng nhóm thao tác với dòng trên |
| `/orders/ORD-103/cancel` | `/orders/{order_id}/cancel` | Cancel và confirm khác nhau thế nào? |
| Nội dung lỗi tùy ý | Nhóm lỗi đã định nghĩa | Nhóm lỗi nào tăng? |
| Tên file có timestamp | Loại tác vụ hoặc loại tệp | Loại công việc nào bị chậm? |

Đây là bảng ánh xạ minh họa. Với HTTP, nên lấy route template từ cơ chế định tuyến đã biết khi có thể, thay vì tự đoán mọi đoạn số hoặc mọi chuỗi dài đều là mã đối tượng.

Một quy tắc quá rộng có thể gom cả hai endpoint mang ý nghĩa khác nhau. Một quy tắc quá hẹp có thể để lọt các mã UUID, slug hoặc query parameters. Cần thử với các trường hợp bình thường, lỗi, không khớp route và các endpoint mới.

Có thể viết hợp đồng dữ liệu ở mức mô tả:

```text
Tag route:
- Nhận tên route từ bộ định tuyến.
- Không ghép order_id hoặc request_id vào giá trị.
- Trường hợp không phân loại dùng một nhóm dự phòng đã định nghĩa.
- Nhóm dự phòng có người theo dõi để phát hiện phân loại sai.
- Mỗi route mới cần nêu câu hỏi giám sát mà nó phục vụ.
```

Nhóm dự phòng không nên trở thành nơi làm mất mọi khác biệt. Nếu một phần lớn yêu cầu rơi vào `other`, số chuỗi có thể giảm nhưng dữ liệu đã kém hữu ích. Cần đánh giá cả mức độ phân loại đúng và khả năng điều tra.

Chuẩn hóa là thay đổi mô hình dữ liệu. Hãy kiểm tra đơn vị, ý nghĩa và tài sản phụ thuộc như với mọi thay đổi instrumentation khác.

## 9. Tách thông tin tổng hợp khỏi định danh dùng để điều tra

Metric thường có giá trị khi dùng để so sánh các nhóm qua thời gian. Định danh từng giao dịch có thể thích hợp với bằng chứng sự kiện chi tiết hơn, nếu hệ thống có đường lưu và truy cập đáp ứng nhu cầu.

Ví dụ thiết kế cho checkout:

```text
Metrics:
  số lần thanh toán theo env, region, outcome và loại thao tác

Logs hoặc traces được thiết kế phù hợp:
  mã giao dịch, mã yêu cầu và ngữ cảnh cần điều tra từng lần xảy ra
```

Đây là cách phân công câu hỏi, không phải yêu cầu gửi mọi định danh vào logs hay traces. Cần xem việc thu thập, sampling, retention, quyền và khả năng tìm kiếm của đường chi tiết.

Nếu đội bỏ `request_id` khỏi metric rồi nói “lúc cần có thể tra trace”, họ cần chứng minh điều đó trên một tập giao dịch thử:

1. Có định danh liên kết hoặc cách tìm phù hợp.
2. Có bằng chứng được thu thập trong phạm vi đã thống nhất.
3. Bằng chứng còn tồn tại trong cửa sổ hỗ trợ.
4. Người trực có quyền truy cập.
5. Nội dung lấy được đủ trả lời câu hỏi.

Không nên biến một kỳ vọng chưa kiểm chứng thành lý do duy nhất để loại chiều dữ liệu.

Một số nhu cầu nghiệp vụ thực sự cần so sánh theo từng đối tượng. Khi đó, hãy xác định phạm vi: toàn bộ đối tượng hay một nhóm được chọn, truy vấn liên tục hay theo yêu cầu, thời gian giữ và người chịu trách nhiệm. Có thể cần mô hình phân tích khác thay vì đưa mọi định danh vào mọi metric.

Mục tiêu là đặt thông tin ở nơi nó tạo giá trị rõ ràng, với đường sử dụng được kiểm chứng.

## 10. Dùng Metrics without Limits để chọn tags còn queryable

Metrics without Limits cho phép cấu hình các tags còn được dùng trong truy vấn custom metrics qua Include hoặc Exclude tags. Ingested và indexed là hai phần cần phân biệt: bỏ một tag khỏi tập queryable không có nghĩa nguồn đã ngừng gửi tag đó. Đánh giá tác động phải theo mô hình usage đang áp dụng. [Tài liệu Metrics without Limits](https://docs.datadoghq.com/metrics/metrics-without-limits/).

Có thể so sánh hai hướng điều khiển:

| Hướng | Tác động cần đánh giá | Việc cần làm rõ |
|---|---|---|
| Sửa nguồn phát | Dữ liệu nào được gửi từ nguồn | Cách triển khai, tổng hợp và các nguồn dùng chung |
| Cấu hình queryable tags | Chiều nào còn dùng để truy vấn trong nền tảng | Truy vấn, monitor và tài sản nào phụ thuộc chiều đó |

Hai hướng có thể bổ sung cho nhau. Ví dụ, cấu hình queryable có thể hỗ trợ kiểm soát phần truy vấn trong khi đội ứng dụng sửa nơi phát giá trị không kiểm soát. Nhưng không nên báo đã giảm dữ liệu nguồn nếu mới thay cấu hình phía sau điểm gửi.

Giả sử metric thử nghiệm có các tags:

```text
env, service, region, operation, outcome, request_id
```

Một đề xuất của bài tập là giữ các chiều phục vụ so sánh vận hành, đồng thời đánh giá loại `request_id` khỏi phần queryable. Trước khi lưu, người học cần liệt kê câu hỏi sẽ mất:

> Không còn dùng metric này để lọc theo một mã yêu cầu cụ thể.

Nếu đó là khả năng đã được yêu cầu, phải giải quyết nhu cầu bằng một thiết kế được chấp nhận trước khi thay đổi. Nếu chưa từng là nhu cầu của metric, đề xuất dễ đánh giá hơn.

Include và Exclude có cách quản trị khác nhau. Include yêu cầu biết rõ tập chiều cần giữ; Exclude yêu cầu tiếp tục theo dõi tags mới ngoài danh sách loại. Không có cách nào tự thay công việc xác định chủ sở hữu và mục đích sử dụng.

## 11. Ước lượng tác động và kiểm tra tài sản phụ thuộc

Bản ước lượng giúp đánh giá phương án trước khi áp dụng, nhưng vẫn là kết quả dựa trên dữ liệu và giả định của công cụ. Cần ghi cả cấu hình đề xuất và cửa sổ được dùng.

Trong Metrics Catalog, có thể xem Related Assets để xác định dashboard, monitor, notebook hoặc SLO dùng metric và tags liên quan. Công cụ ước lượng cardinality cho cấu hình tags hiện yêu cầu metric cũ hơn 48 giờ; metric mới chưa có ước lượng không có nghĩa tác động bằng không. [Tài liệu Metrics Catalog](https://docs.datadoghq.com/metrics/catalog/).

Một bảng phụ thuộc do đội tự lập có thể là:

| Tài sản giả định | Cách dùng tag | Đánh giá trước thay đổi |
|---|---|---|
| Dashboard lỗi theo vùng | Group by `region` | Cần giữ khả năng này |
| Monitor lỗi một môi trường | Filter theo `env` | Cần kiểm tra điều kiện vẫn đúng |
| Notebook đối chiếu rollout | So sánh `version` | Cần hỏi chủ sở hữu trước khi bỏ chiều |
| Truy vấn API của công cụ nội bộ | Filter theo `operation` | Cần xác nhận bên sử dụng |
| Biểu đồ tổng số yêu cầu | Không group theo tag định danh | Có thể vẫn chạy dù mất một chiều chi tiết |

Bảng là ví dụ tài sản, không bảo đảm công cụ tự phát hiện mọi phụ thuộc bên ngoài. Cần hỏi chủ sở hữu của các truy vấn theo lịch, công cụ nội bộ và công việc chỉ chạy theo mùa.

Đừng coi “không được truy vấn gần đây” là bằng chứng duy nhất rằng metric hoặc tag vô dụng. Một báo cáo đối soát có thể chỉ chạy vào cuối kỳ; một truy vấn khôi phục có thể chỉ dùng khi có sự cố.

Tương tự, biểu đồ tổng vẫn có đường dữ liệu không chứng minh các nhóm bên dưới còn đúng. Một kiểm tra meaningful cần mở truy vấn có filter và group-by quan trọng, xem nhóm dự kiến, giá trị và trạng thái của monitor tương ứng.

Kết quả ước lượng nên được ghi bằng đơn vị rõ ràng: “ước lượng indexed custom metrics” hoặc “ước lượng points”, không dùng một nhãn chung “giảm dữ liệu” cho mọi trường hợp.

## 12. Bỏ tag còn phải giữ đúng ý nghĩa giá trị đo

Giảm số khóa phân biệt chỉ là một phần của thay đổi. Khi nhiều chuỗi được gom về một nhóm, cần biết phép tổng hợp nào phù hợp.

Xét ví dụ giả định:

| Metric | Hai giá trị theo instance | Câu hỏi sau khi bỏ instance |
|---|---|---|
| Số sự kiện trong cùng cửa sổ | 3 và 5 | Có phải hai tập sự kiện không trùng, để tổng là 8 không? |
| Độ sâu hàng đợi của hai hàng độc lập | 3 và 5 | Cần tổng số chờ, trung bình hay giá trị lớn nhất? |
| Số dư cùng một đối tượng được hai nguồn đọc | 3 và 3 | Có đang đo trùng cùng một trạng thái không? |
| p95 độ trễ của hai nhóm | 120 và 300 | Không thể tự coi trung bình hai p95 là p95 chung |

Bảng là bài tập ngữ nghĩa, không mô tả một hàm tổng hợp mặc định của Datadog.

Một sửa đổi tại collector cần trả lời: các chuỗi được gom bằng phép nào, tại thời điểm nào và với metric type nào? Việc xóa tag khỏi chuỗi văn bản mà không thiết kế lại cách tổng hợp có thể làm dữ liệu chồng nhau hoặc mất ý nghĩa.

Có thể đặt ba tiêu chí độc lập:

```text
Định danh:
  Các nhóm sau thay đổi có đúng cấu trúc mong muốn không?

Giá trị:
  Phép tổng hợp có giữ ý nghĩa đại lượng cần đo không?

Sử dụng:
  Các truy vấn và cảnh báo có còn trả lời đúng câu hỏi không?
```

Nếu chỉ đạt tiêu chí định danh, chưa đủ để đưa ra kết luận vận hành.

Đối với tags ở host, container hoặc instance, cần đặc biệt hiểu metric đo một tài nguyên riêng hay một đại lượng nghiệp vụ có thể cộng gộp. Cùng một tag có thể cần thiết ở metric hạ tầng và không cần ở metric tổng hợp của dịch vụ.

Việc thay đổi queryable tags bằng một tính năng hỗ trợ của nền tảng cũng không thay thế kiểm tra ngữ nghĩa. Người sở hữu metric vẫn phải xác định kết quả mà họ cần nhìn.

## 13. Kiểm tra tags được bổ sung tự động và nguồn dùng chung

Không phải tag nào cũng được viết trực tiếp cạnh lệnh phát metric. Tags có thể đến từ cấu hình Agent, integration, môi trường container hoặc cơ chế gắn tags của thư viện.

Datadog có các thiết lập riêng như `DD_CHECKS_TAG_CARDINALITY` và `DD_DOGSTATSD_TAG_CARDINALITY` để điều khiển mức tag cardinality cho các đường tương ứng. Không nên đổi các thiết lập này như một công tắc giảm chi phí chung khi chưa biết tags nào bị ảnh hưởng. [Tài liệu Assigning Tags](https://docs.datadoghq.com/getting_started/tagging/assigning_tags/).

Một bản đồ nguồn tags có thể ghi:

| Nơi bổ sung | Câu hỏi cần kiểm tra |
|---|---|
| Mã ứng dụng | Có ghép định danh hoặc văn bản tự do vào tags không? |
| Thư viện dùng chung | Có thay đổi làm nhiều dịch vụ cùng phát tag mới không? |
| Agent hoặc integration | Có chiều host, thiết bị hoặc tài nguyên tự động nào? |
| Container và orchestration | Có nhãn tạm thời được đưa vào nhiều metric không? |
| Collector hoặc bước chuyển đổi | Có nhân bản, đổi tên hoặc bổ sung chiều từ nội dung sự kiện không? |
| Metric được tạo từ telemetry khác | Những trường nào được chọn làm chiều của metric? |

Đây là danh sách nơi cần hỏi trong một kiến trúc; một hệ thống cụ thể có thể chỉ dùng một phần.

Nếu nhiều metric cùng tăng tag `container_id` sau một thay đổi cấu hình, hướng điều tra có thể khác với trường hợp chỉ một metric phát `request_id`. Trường hợp đầu gợi ý kiểm tra nguồn gắn tags dùng chung; trường hợp sau gợi ý kiểm tra instrumentation cụ thể.

Với thay đổi dùng chung, nên bắt đầu bằng một nhóm được xác định. Việc giảm số chuỗi của một metric nghiệp vụ không bảo đảm mọi metric hạ tầng cũng có thể bỏ cùng tag. Cần phân biệt nhu cầu tổng hợp theo dịch vụ và nhu cầu định vị một tài nguyên có vấn đề.

Kết quả điều tra nên nêu cả phạm vi ảnh hưởng: “tag do thư viện X thêm cho ba dịch vụ”, thay vì chỉ ghi “xóa tag X”. Phạm vi giúp xác định người triển khai và các tài sản cần kiểm chứng.

## 14. Cardinality giảm chưa phải kết luận về tiền

Phân tích cardinality giúp hiểu cấu trúc dữ liệu. Kết luận về chi phí cần thêm mô hình usage, đơn vị, kỳ đo và hợp đồng.

Với tổ chức dùng Metric Name Pricing, Datadog thay một số biểu đồ và phần ước lượng từ timeseries sang point volume. Các estimated usage metrics theo cardinality cũ không tiếp tục là nguồn usage cho mô hình đó. Vì thế, cần xác nhận đang nhìn số chuỗi, điểm đo hay số tên metric trước khi so sánh. [Tài liệu Metrics Experience Changes for Metric Name Pricing](https://docs.datadoghq.com/metrics/guide/metric_name_pricing_experience/).

Báo cáo giả định sau có thể dùng để học cách diễn giải:

| Thước đo đã xác định | Trước | Sau |
|---|---:|---:|
| Số bộ tags trong tập mẫu cố định | 20.000 | 200 |
| Tổng số sự kiện nghiệp vụ trong tập mẫu | 20.000 | 20.000 |
| Số nhóm route cần theo dõi | 8 | 8 |
| Số tiền của kỳ thực tế | Chưa có | Chưa có |

Từ đây có thể nói phép biến đổi làm số bộ tags trong tập mẫu giảm 99%, đồng thời số sự kiện và số nhóm route của ví dụ không đổi.

Chưa thể nói hóa đơn giảm 99%. Bảng không có đơn giá, không có mọi metric, không có toàn kỳ và chưa xác minh tác động usage ngoài mẫu. Nó cũng chưa nói các truy vấn chi tiết còn đáp ứng được hay không.

Một báo cáo đủ để ra quyết định nên tách:

1. **Hiệu quả cấu trúc:** số chuỗi hoặc chiều dữ liệu thay đổi thế nào.
2. **Hiệu quả vận hành:** những câu hỏi cần thiết còn trả lời được không.
3. **Hiệu quả usage:** chỉ tiêu đo của mô hình đang áp dụng thay đổi ra sao.
4. **Hiệu quả tiền:** chi phí thực tế hoặc ước tính có căn cứ nào đã thay đổi.

Nếu chưa đủ dữ liệu ở một phần, ghi “chưa xác minh” thay vì lấp chỗ trống bằng cùng tỷ lệ với phần khác.

## 15. Thiết kế một thay đổi có thể kiểm chứng

Một thay đổi nhỏ nên có tiêu chí trước khi áp dụng. Với metric `checkout.requests`, có thể viết phiếu giả định:

```text
Vấn đề:
  route chứa mã đơn hàng và tạo nhiều giá trị mới.

Phạm vi thử:
  môi trường lab, một phiên bản ứng dụng, một metric.

Thay đổi:
  dùng route template đã được xác định từ bộ định tuyến.

Kỳ vọng:
  số nhóm route ổn định theo tập endpoint;
  vẫn phân biệt confirm và cancel;
  vẫn tính được tổng sự kiện và lỗi theo region.

Bằng chứng:
  bộ dữ liệu thử biết trước;
  truy vấn trước và sau;
  chỉ tiêu usage có đơn vị;
  thời điểm bắt đầu áp dụng.

Điểm dừng:
  mất nhóm quan trọng, sai số đếm hoặc lỗi monitor cần bảo vệ.
```

Phiếu này mô tả mục tiêu và kiểm chứng, chưa phải lệnh triển khai.

Khi được phép thực hành trên hệ thống, cần dùng dữ liệu sau thời điểm thay đổi để đánh giá luồng mới. Một cửa sổ chứa cả cấu trúc tags cũ và mới có thể làm người xem tưởng thay đổi không hiệu quả hoặc tạo ra mức tăng tạm thời khó giải thích.

Cũng cần kiểm tra tải tương đương. Nếu dữ liệu giảm trong lúc lưu lượng nghiệp vụ cũng giảm, không thể quy toàn bộ mức giảm cho việc sửa tag.

Một bảng nghiệm thu nên có hai nhóm:

| Nhóm | Nội dung |
|---|---|
| Cấu trúc và usage | Tag nào còn, giá trị mới thuộc nhóm nào, đơn vị usage nào thay đổi |
| Chức năng quan sát | Tổng số, phân nhóm, tỷ lệ, monitor và đường điều tra chi tiết |

Không nên dùng việc khôi phục cấu hình làm lý do bỏ qua kiểm chứng. Khôi phục có thể phục hồi cách phát dữ liệu mới, nhưng không tự tạo lại các chiều đã không được giữ trong khoảng thử. Phạm vi nhỏ giúp giảm tác động của điều chưa biết.

## 16. Ngăn tái diễn bằng hợp đồng tags và chủ sở hữu

Sau khi xử lý một đợt tăng, cần biến bài học thành một quy tắc có người chịu trách nhiệm. Nếu chỉ chỉnh một metric rồi kết thúc, thư viện hoặc dịch vụ mới có thể tiếp tục đưa cùng loại định danh vào tag khác.

Datadog có hướng dẫn governance theo các phần nhìn thấy usage, quy trách nhiệm, hành động và phòng ngừa. Cardinality Explorer là công cụ trong quy trình này, không thay thế người sở hữu quyết định dữ liệu. [Tài liệu Best Practices for Custom Metrics Governance](https://docs.datadoghq.com/metrics/guide/custom_metrics_governance/).

Một hợp đồng tags giả định cho nhóm metric thanh toán:

| Tag | Miền giá trị dự kiến | Mục đích | Chủ sở hữu |
|---|---|---|---|
| `env` | Danh sách môi trường đã thống nhất | Tách phạm vi vận hành | Đội nền tảng |
| `region` | Danh sách vùng triển khai | Khoanh vùng lỗi | Đội vận hành |
| `operation` | Các loại thao tác đã định nghĩa | So sánh hành vi | Đội ứng dụng |
| `outcome` | Các nhóm kết quả được kiểm soát | Đếm và cảnh báo lỗi | Đội ứng dụng |
| `version` | Giá trị theo quy tắc phát hành | Đối chiếu rollout | Đội phát hành |

Hợp đồng cần quy định thêm cách xử lý giá trị chưa biết, người duyệt chiều mới và bằng chứng cho nhu cầu sử dụng. Không nên chỉ có một danh sách cấm dài mà không có đường đề xuất ngoại lệ hợp lý.

Khi cần áp dụng chính sách cho một nhóm metric, Tag Indexing Rules hỗ trợ phạm vi theo tên hoặc prefix và có phần xem các metric chịu ảnh hưởng. Việc lựa chọn phạm vi, ngoại lệ và cấu hình hiện hữu cần được kiểm tra trước khi lưu. [Tài liệu Tag Indexing Rules](https://docs.datadoghq.com/metrics/guide/tag-indexing-rules/).

Một prefix có thể bao gồm nhiều đại lượng với nhu cầu khác nhau. Do đó, không suy luận “cùng namespace thì bỏ cùng mọi tag”. Cần xem các nhóm metric, nguồn và truy vấn quan trọng nằm trong phạm vi đó.

Có thể theo dõi sự tái diễn bằng các dấu hiệu như số giá trị tăng đột biến, nhóm dự phòng tăng nhiều hoặc usage thay đổi sau rollout. Chọn chỉ tiêu và ngưỡng theo đường usage thật của tổ chức; ngưỡng minh họa trong một bài học không phải giới hạn áp dụng chung.

## 17. Thực hành: điều tra một metric và kiểm chứng một phương án

Bài tập có thể làm hoàn toàn trên giấy với tập dữ liệu dưới đây. Nếu có môi trường Datadog được phép sử dụng, chỉ cần đối chiếu quy trình đọc và thiết kế trên một metric thử nghiệm; không bắt buộc thay đổi production.

### Bộ dữ liệu giả định

Cố định tên metric, host, khoảng quan sát và mọi thuộc tính không xuất hiện trong bảng. Mỗi dòng là một sự kiện count bằng 1:

| Dòng | `region` | `route` | `outcome` | `request_id` |
|---|---|---|---|---|
| 1 | region-a | /orders/101/confirm | success | req-001 |
| 2 | region-a | /orders/102/confirm | success | req-002 |
| 3 | region-a | /orders/103/confirm | failed | req-003 |
| 4 | region-a | /orders/104/cancel | success | req-004 |
| 5 | region-b | /orders/105/confirm | success | req-005 |
| 6 | region-b | /orders/106/confirm | failed | req-006 |
| 7 | region-b | /orders/107/cancel | success | req-007 |
| 8 | region-b | /orders/108/cancel | success | req-008 |

Yêu cầu vận hành của bài tập là: đếm tổng sự kiện, đếm lỗi theo vùng và phân biệt hai loại thao tác confirm/cancel. Không yêu cầu tìm mã yêu cầu bằng metric.

### Bước 1: đếm và nhận diện giả thuyết

Trong tập này:

- Có 2 giá trị `region`.
- Có 8 giá trị `route` thô.
- Có 2 giá trị `outcome`.
- Có 8 giá trị `request_id`.
- Có 8 bộ tags phân biệt.

Mục cuối không được tính bằng 2 × 8 × 2 × 8. Nó được tính từ tám dòng thực sự xuất hiện.

Giả thuyết cần ghi: route thô và request ID đang đưa định danh từng sự kiện vào metric. Cần kiểm tra nguồn phát và thiết kế nhóm trước khi kết luận thay đổi nào phù hợp.

### Bước 2: thử từng phương án trên mô hình

**Phương án A: chỉ bỏ request ID, vẫn giữ route thô.**

Mỗi dòng vẫn có route khác nhau. Vì vậy, trong tập mẫu, số bộ phân biệt vẫn là 8.

**Phương án B: chỉ chuẩn hóa route, vẫn giữ request ID.**

Đổi route thành `/orders/{order_id}/confirm` hoặc `/orders/{order_id}/cancel`, nhưng request ID còn khác nhau. Số bộ vẫn là 8.

**Phương án C: chuẩn hóa route và bỏ request ID khỏi các chiều của mô hình.**

Các dòng gộp thành sáu nhóm:

| Region | Loại thao tác | Outcome | Count |
|---|---|---|---:|
| region-a | confirm | success | 2 |
| region-a | confirm | failed | 1 |
| region-a | cancel | success | 1 |
| region-b | confirm | success | 1 |
| region-b | confirm | failed | 1 |
| region-b | cancel | success | 2 |

Tổng count vẫn là 8; mỗi vùng có một sự kiện failed. Số bộ tags của mô hình giảm từ 8 xuống 6, tức 25%.

Đây là kết quả toán học của tập mẫu và cách tổng hợp count đã nêu. Nó không dự báo rằng một metric thật sẽ giảm đúng 25% usage hoặc tiền.

### Bước 3: đánh giá nhu cầu còn lại

Đối với phương án C, hãy trả lời:

1. Còn phân biệt confirm và cancel không?
2. Còn đếm lỗi theo từng vùng không?
3. Có thể tìm req-003 bằng metric đã biến đổi không?
4. Việc mất khả năng ở câu 3 có phù hợp yêu cầu đã giao không?
5. Nếu công việc thực tế cần tìm req-003, đường bằng chứng nào phải được thiết kế và kiểm chứng?

Các câu 1–2 được đáp ứng trong bảng nhóm. Câu 3 không được đáp ứng bằng metric này. Câu 4 phụ thuộc yêu cầu đã thống nhất; trong bài tập, việc tìm từng request không nằm trong yêu cầu metric.

### Bước 4: đối chiếu với cách dùng Cardinality Explorer

Nếu có một metric thử nghiệm tương ứng, người học ghi tên, thời gian và tags đáng chú ý từ công cụ, rồi so sánh với mô hình. Ghi cấu hình queryable hiện tại trước khi đọc một ước lượng mới.

Không cần ép số của công cụ trùng bài tập nếu dữ liệu thật có thêm host, nguồn hoặc khoảng quan sát khác. Nhiệm vụ là giải thích sự khác biệt và xác định phần dữ liệu đã được xét.

Sản phẩm hoàn thành gồm: bảng đếm, giả thuyết nguồn phát, một phương án, danh sách câu hỏi còn trả lời được và kế hoạch kiểm chứng usage phù hợp.

## 18. Tự đánh giá kết quả điều tra

**Cardinality Explorer cho thấy tag có rất nhiều giá trị. Có thể loại tag ngay không?**

Cần xem tag phục vụ câu hỏi nào, nó tương quan với các tag khác ra sao và tài sản nào phụ thuộc. Số giá trị là căn cứ chọn ứng viên; quyết định thay đổi còn cần giá trị sử dụng và bằng chứng tác động.

**Bỏ tag nhiều giá trị nhưng số chuỗi không giảm có phải công cụ sai không?**

Chưa có cơ sở kết luận như vậy. Những tag khác có thể vẫn phân biệt các dòng. Cũng cần kiểm tra phần ingested hoặc indexed đang xem, cửa sổ thời gian và cấu hình đã áp dụng. Bài tập route/request ID minh họa trường hợp một thay đổi riêng lẻ chưa đủ làm các khóa gộp lại.

**Tăng số điểm gửi trên cùng bộ tags có giống tăng cardinality không?**

Đây là hai chiều khác nhau. Số điểm theo thời gian và số bộ định danh cần được đọc bằng đơn vị riêng. Tác động usage cần xét theo mô hình thực tế, không lấy một quy tắc của mô hình khác áp sang.

**Băm request ID có giải quyết việc mỗi yêu cầu tạo một tag value không?**

Nếu mỗi ID vẫn tương ứng một giá trị phân biệt, số nhóm vẫn gần như giữ nguyên. Cần thay đổi cách nhóm hoặc nơi lưu định danh, không chỉ cách biểu diễn chuỗi.

**Dashboard tổng vẫn chạy sau khi bỏ tag có đủ để nghiệm thu không?**

Chưa đủ. Cần kiểm tra truy vấn có filter, group-by, monitor, SLO và các công việc phụ thuộc trong phạm vi thay đổi. Đường tổng có thể còn trong khi một chiều khoanh vùng quan trọng đã mất.

**Thế nào là một kết luận điều tra có thể hành động?**

Kết luận cần nêu metric và phạm vi thời gian, tag liên quan, nguồn tạo giá trị, phương án kiểm soát, khả năng quan sát cần bảo vệ và usage sẽ đo. Nếu chưa xác minh được một phần, phải chỉ rõ thay vì biến giả thuyết thành sự thật.

Kiểm soát cardinality hiệu quả là giữ các chiều có giá trị, giải thích được các tổ hợp phát sinh và kiểm chứng cả usage lẫn khả năng điều tra sau thay đổi.
