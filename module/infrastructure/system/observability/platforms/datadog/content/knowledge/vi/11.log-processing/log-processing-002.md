# Thứ tự pipeline và bộ lọc chọn bản ghi

Một log mới được tiếp nhận có thể còn chứa thông tin quan trọng trong message, mang tên service chưa chuẩn hoặc chưa có mức độ lỗi đúng. Pipelines và processors biến dữ liệu đó thành những trường có thể tìm, nhóm và tương quan.

Kết quả phụ thuộc cả điều kiện chọn lẫn thứ tự. Một pipeline lọc theo thuộc tính chưa được parser tạo sẽ không nhìn thấy cùng dữ liệu với pipeline đặt sau parser. Một bước chuẩn hóa service cũng có thể làm những pipeline phía sau bắt đầu khớp một nhóm bản ghi khác.

Bài học giải thích cách thiết kế thứ tự có chủ đích trong Datadog, đọc bộ lọc và kiểm chứng bằng các log tổng hợp. Mục tiêu là biết bản ghi nào được xử lý bởi bước nào và vì sao kết quả cuối có dạng đang thấy.

## 1. Pipeline filter và processor có nhiệm vụ khác nhau

| Thành phần | Nhiệm vụ | Ví dụ |
| --- | --- | --- |
| Pipeline filter | Chọn những logs được pipeline xử lý | Chọn source của ứng dụng checkout |
| Processor | Biến đổi hoặc làm giàu log phù hợp | Parse message, chuẩn hóa trường, gán category |
| Thứ tự pipelines | Quy định trình tự các phạm vi xử lý | Parse trước khi pipeline sau lọc theo trường vừa tạo |
| Thứ tự processors | Quy định trình tự xử lý trong pipeline | Lấy trường số trước khi tính toán từ trường đó |

Filter không tự thực hiện mọi phép biến đổi mà nó nhắc tới. Processor cũng không bảo đảm áp dụng đúng nguồn nếu pipeline filter quá rộng.

### 1.1. Không khớp pipeline không có nghĩa log bị loại khỏi Datadog

Một log không khớp filter của pipeline chỉ không được xử lý bởi pipeline đó. Nó vẫn đi theo đường xử lý/lưu giữ tương ứng của hệ thống và có thể khớp pipeline khác.

Bộ lọc pipeline cần được phân biệt với rule loại ở Agent, cơ chế hủy/định tuyến dữ liệu riêng và chính sách indexing/exclusion. Những cơ chế này nằm ở các ranh giới khác và có tác động khác.

### 1.2. Không mặc định first-match-wins

Một log có thể được nhiều pipelines phù hợp xử lý theo thứ tự. Nó không tự dừng ở pipeline đầu tiên chỉ vì đã khớp.

Nếu hai pipeline đều áp dụng một phép chuyển đổi lên cùng dữ liệu, cần hiểu tương tác. Tên pipeline “checkout only” không ràng buộc điều kiện bên trong nếu filter thực sự vẫn rất rộng.

## 2. Mô hình xử lý tuần tự

```mermaid
flowchart TD
    L[Log ở trạng thái hiện tại] --> A{Khớp filter A?}
    A -->|Có| PA[Chạy processors của A]
    A -->|Không| B{Khớp filter B?}
    PA --> B
    B -->|Có| PB[Chạy processors của B]
    B -->|Không| C[Tiếp tục các bước sau]
    PB --> C
```

Pipeline phía sau cần được thiết kế với trạng thái dữ liệu mà những bước trước có thể tạo ra. Thay đổi một pipeline sớm có thể ảnh hưởng các pipeline lọc hoặc xử lý dựa trên kết quả đó.

Mô hình này không có nghĩa mọi processor luôn ghi đè trường như nhau. Các remapper và processor có quy tắc xử lý, ưu tiên, nguồn ứng viên hoặc hành vi khi trường đã tồn tại riêng. Cần xem cơ chế cụ thể, tránh giả định “bước cuối luôn thắng”.

## 3. Đọc một bộ lọc có phương pháp

Một filter thường chọn theo source, service, tag hoặc thuộc tính đã có tại thời điểm đó.

Ví dụ:

```text
source:checkout_text env:lab
```

Ý định là chọn nguồn `checkout_text` trong môi trường lab, với giả định những ngữ cảnh này đã được nhận diện phù hợp.

Một điều kiện dựa trên thuộc tính tùy chỉnh:

```text
service:checkout-api @event_name:request_completed
```

`event_name` phải có sẵn như một thuộc tính có thể dùng theo cơ chế truy vấn đó. Chỉ có chuỗi `event_name=...` trong message chưa tự chứng minh filter thuộc tính sẽ khớp.

### 3.1. Phân biệt trường chuẩn, tag và thuộc tính

Cú pháp cho service/source hoặc tag có thể khác thuộc tính tùy chỉnh dùng dấu `@`. Kiểm tra dữ liệu thực tế và loại trường.

Một log có khóa JSON tên service chưa chắc đã có service chuẩn đúng nếu pipeline/remapper chưa nhận diện theo thiết kế. Một log có chữ error trong message cũng chưa tự có trạng thái chuẩn là error.

### 3.2. Viết nhóm điều kiện rõ ràng

Ví dụ ý định production của một trong hai service:

```text
env:prod (service:checkout-api OR service:inventory-api)
```

Dùng dấu ngoặc để thể hiện phạm vi OR. Không dựa vào cách người đọc tự hiểu một chuỗi nhiều điều kiện.

Cú pháp boolean, toán tử và kiểu trường phải được kiểm chứng theo bộ lọc thực tế. Không sao chép một regex của Agent vào pipeline filter rồi kỳ vọng nó có cùng nghĩa.

### 3.3. Điều kiện phủ định chỉ chọn phạm vi xử lý

Một pipeline filter loại khỏi phạm vi một sự kiện, ví dụ bằng điều kiện phủ định phù hợp, không tự xóa bản ghi đó khỏi toàn tuyến. Nó chỉ không cho pipeline này xử lý bản ghi.

Nếu mục tiêu là giảm dữ liệu gửi hoặc thay chính sách lưu giữ, cần dùng cơ chế đúng ở ranh giới đó. Đừng gọi mọi điều kiện “exclude” là cùng một hành động.

## 4. Ví dụ log cần đi qua nhiều bước

Giả sử log ở đầu đường xử lý có trạng thái khái niệm:

```text
Source: checkout_text
Service ban đầu: container-runtime
Env: lab
Message:
  INFO component=checkout-api event=request_completed status=503 duration_ms=1200
```

Đây là mô tả dữ liệu đã nhận, không phải payload API đầy đủ. Mục tiêu cuối:

```text
service = checkout-api
event_name = request_completed
http_status_code = 503
request_duration_ms = 1200
outcome = error
```

### 4.1. Pipeline A: parse nguồn

Filter:

```text
source:checkout_text env:lab
```

Processor parse message thành những trường có nghĩa:

```text
app_service = checkout-api
event_name = request_completed
http_status_code = 503
request_duration_ms = 1200
```

Parser cần xác định kiểu của trường số theo cơ chế hỗ trợ. Chuỗi `"1200"` và giá trị numeric 1200 có thể dẫn tới khả năng xử lý khác nhau ở bước sau.

### 4.2. Pipeline B: chuẩn hóa service

Pipeline có phạm vi phù hợp với nguồn và sử dụng trường `app_service` đã được tạo để chuẩn hóa service bằng processor/remapper tương ứng.

Kết quả mong muốn:

```text
service = checkout-api
```

Cần thiết kế rõ nơi nào có trách nhiệm gán service. Không thêm nhiều service remapper rồi giả định processor cuối chắc chắn thay mọi giá trị trước đó; các remapper có quy tắc ưu tiên riêng.

### 4.3. Pipeline C: xử lý sự kiện kết quả

Filter:

```text
service:checkout-api @event_name:request_completed
```

Ở thời điểm này, service và event_name đã có theo thiết kế. Processor phân loại outcome từ dữ liệu đã parse và hợp đồng lỗi của ứng dụng.

Với mẫu 503:

```text
outcome = error
```

Phân loại cụ thể cần xét ý nghĩa nguồn. Không mặc định mọi mã HTTP ngoài 2xx đều có cùng mức nghiêm trọng hoặc mọi lỗi child operation đều là lỗi request cuối cùng.

### 4.4. Pipeline D: làm giàu cho nhóm lỗi

Filter có thể chọn:

```text
service:checkout-api @outcome:error
```

Pipeline này chỉ có điều kiện khớp sau khi outcome đã được nhận diện theo thiết kế trước đó. Nó có thể bổ sung thông tin phân loại phù hợp, miễn là không phá ngữ cảnh gốc cần dùng.

### 4.5. Trạng thái qua từng bước

| Giai đoạn | Service | `event_name` | `outcome` | Bước kế tiếp có thể dựa vào |
| --- | --- | --- | --- | --- |
| Đầu vào | `container-runtime` | Chưa parse | Chưa có | Source/env có sẵn |
| Sau A | Chưa đổi | `request_completed` | Chưa có | `app_service`, trường sự kiện/số |
| Sau B | `checkout-api` | Có | Chưa có | Service chuẩn |
| Sau C | `checkout-api` | Có | `error` | Phân loại outcome |
| Sau D | Theo hợp đồng | Có | Có | Metadata cuối để truy vấn |

## 5. Đổi thứ tự sẽ thay điều gì?

### 5.1. Đặt C trước A

Filter C dùng `event_name` nhưng parser A chưa tạo trường đó. Bản ghi có thể không khớp C, dù message chứa đúng chữ sự kiện.

Đưa A xuống dưới không làm C tự chạy lại với trạng thái mới theo ý định. Thứ tự phải thể hiện phụ thuộc dữ liệu.

### 5.2. Đặt C trước B

Service vẫn là `container-runtime`, nên filter `service:checkout-api` chưa chọn bản ghi như mong muốn. Khi B chuẩn hóa sau đó, cơ hội xử lý ở vị trí C trước đã không còn cùng trạng thái.

### 5.3. Đặt D trước C

Outcome chưa có, nên bước dành cho lỗi có thể không chạy. Chỉ nhìn log cuối đã có outcome dễ khiến người điều tra thắc mắc vì sao D không bổ sung trường. Cần xem outcome được tạo ở thời điểm nào.

### 5.4. Đổi một filter sớm ảnh hưởng downstream

Nếu A đổi filter và bỏ sót một source mới, các pipeline sau có thể thiếu trường. Triệu chứng xuất hiện ở D nhưng nguyên nhân bắt đầu ở A.

Khi chẩn đoán, tìm bước đầu tiên kết quả khác kỳ vọng thay vì chỉ sửa processor nơi thấy trường thiếu cuối cùng.

## 6. Thiết kế phụ thuộc rõ và tránh xử lý lặp

### 6.1. Giữ một chủ sở hữu cho trường chuẩn quan trọng

Các trường như service, timestamp và mức độ có ảnh hưởng lớn đến tìm kiếm, tương quan và monitor. Xác định nguồn nào chuẩn và bước nào được phép chuẩn hóa.

Nếu nhiều integration cùng có thể xử lý log, kiểm tra phạm vi filter để không áp remapper không liên quan. Quy tắc của từng processor quan trọng hơn tên hoặc vị trí trực quan của nó.

### 6.2. Không chuyển đổi đơn vị nhiều lần

Ví dụ A tạo:

```text
request_duration_ms = 1200
```

B tính:

```text
request_duration_seconds = request_duration_ms / 1000 = 1,2
```

Nếu một pipeline khác tiếp tục chia trường seconds cho 1000 mà vẫn gọi cùng ý nghĩa, dữ liệu có thể thành 0,0012 giây. Cả hai bước có thể hợp lệ về cú pháp nhưng sai hợp đồng.

Một thiết kế dễ kiểm tra giữ rõ trường nguồn và trường chuẩn hóa, cùng một bước có trách nhiệm chuyển đơn vị. Tránh sửa tại chỗ một trường mà pipeline sau không biết đã đổi nghĩa.

### 6.3. Chọn phạm vi parser đủ hẹp

Một parser của format checkout không nên được áp cho mọi log chỉ vì có thể tìm thấy vài từ giống nhau. Pattern có thể tạo trường sai hoặc ghi nhận một message không cùng schema.

Dùng source, metadata hoặc dấu hiệu schema đáng tin cậy để giới hạn. Với nguồn mới, kiểm tra format trước khi thêm vào phạm vi chung.

### 6.4. Dùng xử lý lặp có chủ đích

Một số bước có thể được thiết kế để chạy lại mà không đổi kết quả ngoài ý muốn. Ví dụ tạo trường chuẩn từ trường nguồn cố định dễ suy luận hơn liên tục biến đổi kết quả của lần trước.

Không mặc định mọi processor đều có tính chất đó. Kiểm tra các phép nối chuỗi, thêm thuộc tính, chuyển đơn vị hoặc remap có thể thay kết quả khi nhiều pipeline cùng áp dụng.

## 7. Pipeline lồng và phạm vi kế thừa

Khi dùng pipeline lồng theo khả năng hỗ trợ, có thể tổ chức:

```text
Pipeline nguồn checkout
├─ Parse chung
├─ Nhánh kết quả request
│  └─ Phân loại outcome
└─ Nhánh sự kiện background job
   └─ Chuẩn hóa trường riêng
```

Ý nghĩa cần giữ là filter bên ngoài đã giới hạn tập đầu vào. Filter bên trong tiếp tục chọn từ tập đó, không mở rộng ra mọi logs trong tổ chức.

Đừng dùng cấu trúc lồng chỉ để giảm số dòng hiển thị. Nhóm theo schema, phụ thuộc và trách nhiệm để người đọc biết trường nào có trước khi một bước được chạy.

Nếu một nhóm khác muốn tái sử dụng pipeline con, cần hiểu những trường đầu vào mà nó đang phụ thuộc ở lớp ngoài.

## 8. Filter pipeline không phải chính sách truy cập

Một pipeline chỉ xử lý `env:lab` không tự ngăn người dùng xem production ở nơi khác. Phạm vi xử lý và phạm vi quyền có cơ chế khác nhau.

Tuy vậy, thay đổi service, env hoặc các thuộc tính có thể ảnh hưởng các cấu hình downstream dùng chúng, gồm truy vấn, monitor, báo cáo hoặc cơ chế hạn chế truy cập được hỗ trợ.

Vì vậy, thay một remapper hay filter không chỉ là chỉnh giao diện. Cần biết ai dùng kết quả và kiểm chứng phạm vi sau thay đổi.

## 9. Bộ dữ liệu thử cần có cả khớp và không khớp

Một pipeline chỉ thử một log đẹp dễ bỏ sót tương tác. Có thể dùng ma trận:

| Mẫu | Kỳ vọng |
| --- | --- |
| Checkout request hoàn tất, status lỗi | Parse, chuẩn hóa service, outcome error và làm giàu lỗi |
| Checkout request hoàn tất, status thành công | Parse/chuẩn hóa, không nhập nhánh lỗi ngoài ý định |
| Cùng source nhưng sự kiện background | Chỉ các bước có phạm vi phù hợp chạy |
| Source khác có message gần giống | Không bị parser checkout xử lý nếu ngoài phạm vi |
| Thiếu trường hoặc sai format | Có hành vi được nhận diện, không tạo trường giả |
| Trường số thành string không hợp đồng | Phát hiện vấn đề kiểu trước phép tính |
| Log đã có một trường trùng tên | Kiểm tra quy tắc giữ/ghi đè theo processor |
| Schema mới | Xác nhận điều kiện nhận diện và phụ thuộc |

Mỗi mẫu nên là dữ liệu tổng hợp, không cần thông tin thật của người dùng hoặc bí mật ứng dụng.

### Kiểm tra ở từng ranh giới

Với mỗi mẫu, ghi:

```text
Trạng thái trước pipeline
Filter có khớp không
Processor nào đủ đầu vào
Trường nào được tạo/chuẩn hóa
Trạng thái sau pipeline
```

Dùng khả năng thử mẫu của pipeline/processor khi có sẵn, rồi kiểm chứng bằng log mới trong tuyến thực tế. Một bài thử một processor riêng không tự chứng minh toàn thứ tự pipeline đã đúng.

## 10. Áp dụng thay đổi có kiểm soát

### Trước thay đổi

Ghi thứ tự hiện tại, filter, processor quan trọng và các trường mà downstream đang dùng. Xác định nguồn cấu hình chuẩn nếu có quản lý bằng mã hoặc cơ chế tập trung.

### Trong thay đổi

Thử ở phạm vi lab hoặc một nhóm nguồn nhỏ. Thay một phụ thuộc có mục đích thay vì đồng thời đổi nhiều filter, tên trường và thứ tự mà không có mốc kiểm tra.

### Sau thay đổi

Tạo log mới với thời gian rõ, kiểm tra trạng thái cuối và các đối tượng phụ thuộc. Dữ liệu cũ trong Explorer có thể đã được xử lý theo cấu hình trước.

Không mặc định chỉnh pipeline sẽ viết lại mọi log lịch sử. Khả năng xử lý lại dữ liệu nếu có cần được xác nhận riêng theo công cụ và đường dữ liệu.

### Khi có lỗi

Tìm bước đầu tiên sai kỳ vọng, dừng mở rộng và khôi phục cấu hình phù hợp theo quy trình. Giữ các fixture đã phát hiện lỗi để kiểm tra lần sửa tiếp theo.

## 11. Chẩn đoán khi pipeline không cho kết quả dự kiến

### Tình huống A: không có trường đã parse

Kiểm tra theo thứ tự:

1. Log mới đã đến đúng organization và phạm vi tìm chưa?
2. Metadata trước parser có khớp pipeline filter không?
3. Source có cùng format với pattern không?
4. Parser lấy đúng trường đầu vào hay đang parse nhầm lớp message?
5. Có pipeline sau đổi/xóa/ghi đè trường theo cơ chế nào không?

### Tình huống B: log cuối có service đúng nhưng nhánh service không chạy

Kiểm tra service được chuẩn hóa ở vị trí nào. Nếu filter nhánh được đánh giá trước remapper, dữ liệu tại thời điểm đó có thể chưa giống dữ liệu cuối.

### Tình huống C: số liệu duration sai hệ số

Kiểm tra các bước chuyển đơn vị, tên trường nguồn/đích và pipeline chồng nhau. Đừng chỉ sửa nhãn hiển thị để làm con số trông hợp lý.

### Tình huống D: nguồn khác bị phân loại lỗi

Kiểm tra filter quá rộng hoặc một thuộc tính do nguồn tự gửi đang vô tình làm khớp nhánh dành cho schema khác. Cần phân biệt trường nguồn và trường chuẩn hóa, có hợp đồng rõ về độ tin cậy.

### Tình huống E: monitor logs đổi sau khi reorder

Monitor có thể dùng status, service hoặc thuộc tính do pipeline tạo. So sánh dữ liệu mới trước/sau thay đổi, không chỉ query monitor. Việc đổi tập khớp có thể là hệ quả xử lý metadata.

## 12. Tác động lên metric, retention và điều tra

### Metrics từ logs

Một quy tắc tạo metric có thể phụ thuộc `event_name`, outcome hoặc giá trị số được pipeline tạo. Parser thiếu hoặc đơn vị sai sẽ làm metric thay tập đầu vào hoặc giá trị.

### Tìm kiếm và nhóm

Service hoặc trường chuẩn thay đổi có thể làm bộ lọc cũ không còn thấy log mới. Một bản ghi vẫn được tiếp nhận nhưng người dùng tìm theo tên cũ có thể nghĩ là mất logs.

### Các chính sách downstream

Chính sách lập chỉ mục, lưu giữ, định tuyến hoặc quyền được cấu hình theo thuộc tính cần được kiểm tra trong mối quan hệ với giai đoạn tạo thuộc tính đó. Không giả định mọi cơ chế luôn đọc cùng trạng thái hoặc có cùng semantics.

### Che nội dung

Nếu có bước sao chép hoặc làm giàu từ một trường cần che, thứ tự quan trọng: bản sao được tạo trước đó có thể giữ nội dung mà rule khác chưa xử lý. Thiết kế giảm dữ liệu từ nguồn và kiểm tra toàn đầu ra, không chỉ một trường sau cùng.

## 13. Quản lý pipeline như một hợp đồng dữ liệu

Có thể duy trì bảng:

| Pipeline | Filter dựa vào | Tạo/chuẩn hóa | Phụ thuộc | Chủ sở hữu |
| --- | --- | --- | --- | --- |
| Parse checkout text | Source/env có sẵn | App service, event, status code, duration | Schema nguồn | Nhóm checkout/nền tảng |
| Chuẩn hóa service | Nguồn và app_service | Service chuẩn | Parser trước đó | Nhóm nền tảng |
| Kết quả request | Service/event | Outcome theo hợp đồng | Parser và service chuẩn | Nhóm checkout |
| Làm giàu lỗi | Outcome | Trường phân loại hỗ trợ điều tra | Nhánh kết quả | Nhóm phụ trách nguồn |

Bảng giúp người sửa biết thay đổi nào có thể lan xuống dưới. Cùng với fixture và phiên bản cấu hình, nó giúp tránh việc sắp xếp pipeline chỉ theo sở thích hiển thị.

Khi nguồn không còn dùng, xem lại pipeline cùng đối tượng phụ thuộc. Một catch-all cũ có thể tiếp tục khớp nguồn mới ngoài ý định nếu không được quản lý vòng đời.

## 14. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Lọc theo trường chưa parse | Pipeline không khớp | Đặt phụ thuộc tạo trường trước hoặc đổi phạm vi đúng nghĩa |
| Coi pipeline đầu khớp sẽ dừng mọi xử lý | Không thấy tương tác với pipeline sau | Kiểm tra toàn bộ tập pipeline có thể khớp |
| Không khớp được coi là bị xóa | Chẩn đoán sai mất logs | Phân biệt chọn xử lý và loại dữ liệu |
| Nhiều bước cùng gán service/status/date | Kết quả không theo trực giác | Hiểu remapper và chọn nguồn chuẩn |
| Chuyển đơn vị lặp | Số liệu lệch hệ số | Tách trường nguồn/chuẩn và một chủ xử lý |
| Parser quá rộng | Nguồn khác tạo thuộc tính sai | Filter theo schema/nguồn phù hợp |
| Thử chỉ processor riêng | Bỏ sót thứ tự và filter | Kiểm tra cả chuỗi pipeline với fixture |
| Reorder nhưng không xem downstream | Query/metric/monitor đổi nghĩa | Lập danh sách phụ thuộc |
| Dùng log cũ để kết luận cấu hình mới | Kết quả chưa phản ánh thay đổi | Tạo và tìm log sau mốc áp dụng |

## 15. Bài thực hành thứ tự và bộ lọc

Trong môi trường hoặc công cụ thử được phép:

1. Chọn một schema log tổng hợp có thông tin còn trong message.
2. Liệt kê các trường có sẵn ban đầu và trường cần tạo.
3. Thiết kế pipeline parse, chuẩn hóa và phân loại có phụ thuộc rõ.
4. Viết filter cho từng bước theo trạng thái dữ liệu tại thời điểm đó.
5. Dùng ma trận cả bản ghi khớp, không khớp và sai schema.
6. Ghi trạng thái trước/sau từng pipeline.
7. Mô phỏng đổi một cặp thứ tự và giải thích kết quả khác.
8. Kiểm tra một nguy cơ xử lý lặp hoặc remapper chồng nhau.
9. Xác nhận bằng log mới và đối tượng downstream liên quan.
10. Ghi chủ sở hữu, fixture cùng cách khôi phục cấu hình.

Kết quả đạt yêu cầu khi người học truy được một trường cuối về bước tạo ra nó và giải thích được vì sao từng filter khớp hoặc không khớp. Thứ tự pipeline có chủ đích giúp logs trong Datadog giữ ngữ nghĩa ổn định khi nguồn, schema và nhu cầu điều tra mở rộng.