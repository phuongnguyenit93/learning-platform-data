# Triển khai, nâng cấp và giám sát sức khỏe pipeline

Một Observability Pipelines Worker đang chạy chưa đủ để kết luận pipeline khỏe. Nguồn có thể không gửi dữ liệu, cấu hình mới chưa có hiệu lực, processor có thể loại sai sự kiện hoặc destination đang từ chối. Trong một lần nâng cấp, những vấn đề này có thể xuất hiện dù công cụ triển khai báo thành công.

Vận hành pipeline cần nối ba lớp bằng chứng: runtime đúng phiên bản và cấu hình; các thành phần nhận, xử lý, gửi hoạt động đúng; dữ liệu mới đến destination với nội dung cùng ngữ cảnh mong muốn. Đây là cơ sở để triển khai có kiểm soát, nâng cấp theo từng nhóm và phát hiện suy giảm trước khi mất khả năng điều tra hệ thống.

Bài học tập trung vào tuyến logs sử dụng Datadog Observability Pipelines. Các khả năng triển khai, cấu hình từ xa, buffer, health endpoint và telemetry cụ thể phụ thuộc phiên bản Worker, connector và môi trường. Những cấu trúc YAML trong bài mô tả ý định quản lý, không phải schema để nạp trực tiếp vào Worker.

## 1. Xác định đơn vị triển khai

Trước khi cài hoặc đổi phiên bản, ghi rõ pipeline gồm những gì:

```text
Nguồn logs
  → giao thức và source connector
  → Worker hoặc nhóm Workers
  → processors và các nhánh
  → destination connector
  → nơi dữ liệu có thể được sử dụng
```

Control plane quản lý ý định và thông tin vận hành theo khả năng hỗ trợ. Worker thực thi data plane trong môi trường được triển khai. Hai phần có quan hệ nhưng không thay bằng chứng cho nhau.

| Thành phần | Thông tin cần quản lý |
| --- | --- |
| Runtime Worker | Phiên bản/build, gói hoặc image, OS/kiến trúc liên quan |
| Cấu hình pipeline | Nguồn chuẩn, revision, components và thứ tự xử lý |
| Phạm vi triển khai | Môi trường, region, nhóm tài nguyên và chủ sở hữu |
| Sources/destinations | Endpoint, giao thức, quyền và phạm vi dữ liệu |
| Bí mật | Tham chiếu, nơi cấp và quy trình luân chuyển |
| Trạng thái cần giữ | Buffer/checkpoint hoặc dữ liệu runtime theo khả năng |
| Quan sát | Telemetry, kiểm tra tại chỗ và phép thử đầu cuối |

Một hệ thống có nhiều Worker cần biết mỗi instance xử lý phần nguồn nào. Không chỉ ghi tổng số replica mà bỏ qua cách phân phối dữ liệu.

## 2. Trạng thái mong muốn và trạng thái thực tế

### 2.1. Trạng thái mong muốn

Là điều được khai báo trong nguồn cấu hình hoặc hệ thống quản lý: artifact nào, pipeline nào, số instance và các tham số triển khai.

Ví dụ một repository có image phiên bản mới và cấu hình revision B. Điều đó chưa chứng minh các tiến trình đang dùng cả hai thay đổi.

### 2.2. Trạng thái thực tế

Cần xác nhận ở runtime bằng thông tin mà triển khai cung cấp:

- Tiến trình/container nào đang chạy.
- Phiên bản/build thực sự được thực thi.
- Cấu hình nào đã nạp và có lỗi áp dụng không.
- Sources, processors, destinations nào đang hoạt động.
- Dữ liệu mới có đi hết tuyến không.

Trong rollout, một nhóm có thể còn bản cũ còn nhóm khác đã đổi. Một trạng thái tổng hợp màu xanh không nên thay cho việc đối chiếu từng nhóm quan trọng.

### 2.3. Nguồn quản lý chuẩn

Package manager, image máy, container definition, chart, operator hoặc GitOps có thể quản lý runtime theo cách khác nhau. Chọn nguồn thay đổi bền vững phù hợp với triển khai.

Sửa trực tiếp một tài nguyên do bộ điều khiển khác quản lý có thể bị ghi đè. Sửa nguồn chuẩn nhưng chưa áp dụng cũng chưa thay đổi Worker đang chạy.

## 3. Điều kiện trước khi triển khai

### 3.1. Xác nhận tương thích theo toàn tuyến

Kiểm tra phiên bản Worker hỗ trợ đúng source, processor, destination và tùy chọn cấu hình dự kiến. Không chỉ xác nhận một source nhận được HTTP mà bỏ qua schema payload và ngữ nghĩa output.

Nếu pipeline có metrics hoặc tạo metrics từ logs, kiểm tra khả năng đó riêng. Telemetry của Worker không chứng minh nó xử lý được mọi metric ứng dụng.

### 3.2. Quyền và kết nối

Phân biệt các quan hệ:

1. Nguồn được phép gửi đến Worker hoặc Worker được phép đọc nguồn.
2. Worker có thể trao đổi thông tin quản lý theo cơ chế triển khai.
3. Worker có quyền gửi tới từng destination.
4. Hệ thống triển khai tải được artifact và cấp được bí mật.

DNS, proxy, TLS và chính sách mạng cần được kiểm tra từ môi trường Worker. Trình duyệt trên máy người vận hành mở được Datadog không chứng minh mọi endpoint cần thiết đều truy cập được.

### 3.3. Tài nguyên

Ước lượng theo lượng dữ liệu, kích thước bản ghi, công việc processors và khả năng đầu ra. Regex, parse nhiều lớp, lookup hoặc sao chép payload có chi phí khác nhau.

Tài nguyên cần gồm CPU/RAM, mạng và đĩa nếu dùng chức năng cần đĩa. Dung lượng disk buffer không thay cho I/O đủ nhanh, và giới hạn buffer không đồng nghĩa giới hạn toàn bộ bộ nhớ tiến trình.

### 3.4. Nhận diện dữ liệu

Thống nhất service, env, version và định danh nguồn khi có nghĩa. Một collector/Worker không nên làm mọi log mang service hoặc host của chính nó nếu đó không phải nguồn sự kiện.

Chọn fixture không nhạy cảm để kiểm tra. Không cần khóa, token hay payload khách hàng thật để chứng minh pipeline hoạt động.

## 4. Thiết kế nguồn và độ sẵn sàng

### 4.1. Một Worker là một phạm vi lỗi

Nếu mọi nguồn chỉ gửi tới một Worker, việc dừng Worker có thể làm gián đoạn tuyến. Khả năng buffer/retry ở phía trước quyết định một phần ảnh hưởng.

Nhiều Workers có thể tăng khả năng phục vụ khi được thiết kế với cơ chế phân phối nguồn phù hợp. Không mặc định chỉ tăng replica là đã có failover hoặc phân chia công việc đúng.

### 4.2. Connector quyết định cách chia nguồn

Một nguồn chủ động push qua load balancer có đặc điểm khác một nguồn được nhiều consumers đọc. Một file/checkpoint cũng có vòng đời khác với message stream.

Cần xác định:

| Câu hỏi | Lý do |
| --- | --- |
| Một bản ghi được giao cho instance nào? | Biết phạm vi xử lý và cân bằng tải |
| Có nhiều instance cùng đọc không? | Tránh bản sao ngoài ý định |
| Khi một instance dừng, nguồn chuyển ra sao? | Hiểu gián đoạn và retry |
| Trạng thái đọc/buffer nằm ở đâu? | Biết dữ liệu nào theo instance |
| Dữ liệu có yêu cầu thứ tự không? | Tránh suy thứ tự toàn cục từ xử lý song song |

### 4.3. Failover phải giữ chính sách xử lý

Một đường bypass trực tiếp có thể bỏ qua bước che hoặc lọc bắt buộc. Nếu cần tuyến dự phòng, thiết kế nó cùng hợp đồng dữ liệu, không chỉ cùng endpoint cuối.

Không dùng việc gửi tiếp được làm tiêu chí duy nhất nếu đầu ra đã thay đổi nội dung ngoài yêu cầu.

## 5. Chuẩn bị bộ fixture đầu cuối

Một bộ nhỏ có thể gồm:

| Mẫu | Ý nghĩa | Kỳ vọng |
| --- | --- | --- |
| A | Sự kiện ứng dụng hợp lệ | Parse và giữ ngữ cảnh đúng |
| B | Lỗi tổng hợp | Giữ bằng chứng lỗi theo hợp đồng |
| C | Sự kiện được xác định là nhiễu | Bị lọc đúng nhánh theo ý định |
| D | Trường cần che bằng giá trị giả | Đầu ra không còn giá trị fixture gốc ở những vị trí liên quan |
| E | Dữ liệu sai schema | Hành vi lỗi/fallback được thiết kế rõ |
| F | Sự kiện sau khi nguồn hoặc đích phục hồi | Dữ liệu mới đi qua và trạng thái khỏe trở lại |

Ví dụ một nội dung thử:

```json
{
  "service": "learning-checkout-api",
  "env": "lab",
  "event_name": "pipeline_deployment_probe",
  "sequence": 1,
  "duration_ms": 1200,
  "message": "Synthetic pipeline deployment test"
}
```

Nguồn cần phát timestamp hợp lệ theo schema. Sequence là thuộc tính chi tiết của lượt thử, không cần trở thành metric tag mới ở mọi bản ghi.

Định nghĩa số bản ghi logic kỳ vọng theo từng nhánh. Nếu pipeline có fan-out hoặc tách một bản ghi thành nhiều, tổng output không tự bằng tổng input.

## 6. Triển khai lần đầu theo phạm vi nhỏ

```mermaid
flowchart LR
    P[Chuẩn bị runtime và cấu hình] --> V[Thử fixture với công cụ hỗ trợ]
    V --> C[Triển khai một phạm vi lab nhỏ]
    C --> R[Xác nhận phiên bản và cấu hình đã nạp]
    R --> E[Kiểm chứng dữ liệu tại destination]
    E --> O[Đánh giá sức khỏe và sử dụng]
    O --> W[Mở rộng khi đạt tiêu chí]
```

### Bước 1: kiểm tra logic trước khi nối nguồn thật

Dùng preview/test nếu được sản phẩm hỗ trợ, với fixture có cả trường hợp khớp và không khớp. Kết quả preview đúng chưa kiểm tra mạng, bí mật hoặc source/output connector thật.

### Bước 2: triển khai runtime

Cấp artifact, cấu hình, secret reference, network và storage cần thiết qua nguồn quản lý chuẩn. Xác nhận runtime hoạt động, không restart lặp và đã nạp cấu hình dự kiến.

### Bước 3: nối một nguồn có phạm vi rõ

Giữ tuyến cũ hoặc kế hoạch phục hồi theo thiết kế chuyển đổi được phép. Nếu chạy chồng để so sánh, giới hạn nguồn và thời gian, ghi bản sao có thể xuất hiện.

Không vô tình để hai tuyến cùng được tính như traffic thật trong báo cáo hoặc metric từ logs.

### Bước 4: kiểm chứng đầu cuối

Gửi fixture qua source thật. Kiểm tra kết quả ở destination, gồm service/env, timestamp, fields, masking và nhánh được chọn.

Dữ liệu tới Datadog nhưng không thấy ở một query còn có thể do indexing/dataset, thời gian, quyền hoặc parsing. Phân biệt lỗi vận chuyển với lỗi khả năng sử dụng.

### Bước 5: mở rộng có tiêu chí

Dựa trên sức khỏe, tài nguyên, buffer, độ trễ và nội dung đầu ra, mở sang nhóm tiếp theo. Không chỉ dựa vào công cụ triển khai báo thành công.

## 7. Phân lớp giám sát sức khỏe

| Lớp | Bằng chứng | Điều nó chưa chứng minh |
| --- | --- | --- |
| Liveness | Tiến trình còn hoạt động, không crash lặp | Sources/destinations đúng hoặc dữ liệu có nghĩa |
| Cấu hình | Runtime nạp đúng revision theo thông tin hỗ trợ | Processor cho kết quả nghiệp vụ đúng |
| Sẵn sàng nhận | Connector có thể nhận theo phép kiểm tra phù hợp | Dữ liệu đã tới và được giữ ở đích |
| Dòng dữ liệu | Có input, output, lỗi, buffer theo chặng | Nội dung đã parse/che đúng mọi trường hợp |
| Đầu cuối | Fixture đến đúng đích với hợp đồng mong muốn | Bao phủ mọi nguồn hoặc mọi điều kiện tải |

Không dùng một health endpoint thay thế tất cả các lớp. Nếu triển khai cung cấp endpoint kiểm tra, cần hiểu chính xác status của nó phản ánh điều kiện nào.

Trong hệ thống điều phối, một probe quá nghiêm có thể làm restart Worker đang xử lý backlog; probe quá lỏng có thể giữ instance không nhận được dữ liệu trong tuyến. Thiết kế theo semantics thật và vòng đời trạng thái.

## 8. Những tín hiệu cần quan sát theo component

### Sources

- Tốc độ nhận và biến động theo workload.
- Kết nối hoặc quyền đọc thất bại.
- Nguồn im lặng ngoài dự kiến.
- Dữ liệu bị từ chối theo giao thức hoặc schema ở đầu nhận.

Không có input có thể vì không có hoạt động, mất nguồn hoặc đường gửi lỗi. Cần tín hiệu bổ sung để phân biệt.

### Processors

- Lỗi parse hoặc validate.
- Lookup không khớp hoặc field bắt buộc thiếu.
- Số lượng lọc theo loại sự kiện khi thông tin đó có sẵn.
- Thời gian/chi phí xử lý và kích thước dữ liệu thay đổi.

Một filter loại nhiều có thể là chủ đích; cần so với quy tắc và baseline. Processor chạy không lỗi kỹ thuật vẫn có thể gán sai service hoặc đổi đơn vị hai lần.

### Buffer

- Độ đầy cùng giới hạn thực tế.
- Xu hướng tăng/giảm và tuổi dữ liệu đang chờ.
- Dữ liệu bị bỏ hoặc backpressure theo cấu hình.
- Tài nguyên bộ nhớ/đĩa liên quan.

Hàng đợi nhỏ nhưng tăng đều có thể đáng chú ý hơn hàng đợi lớn đang giảm sau một đợt tải.

### Destinations

- Tốc độ gửi thành công theo cách connector định nghĩa.
- Lỗi xác thực, từ chối, giới hạn và lỗi tạm thời.
- Retry và kết quả không rõ.
- Mỗi nhánh có hoạt động đúng không.

Một output khỏe không chứng minh các output còn lại khỏe. Phạm vi ảnh hưởng chéo giữa các nhánh cần được kiểm tra theo kiến trúc thực tế.

### Runtime

CPU, RAM, I/O, dung lượng đĩa, restart và tình trạng tài nguyên. Cần gắn với throughput, kích thước bản ghi và loại công việc, không chỉ xem mức tuyệt đối.

Tên metrics cụ thể phụ thuộc bản triển khai. Không bịa tên metric rồi coi query rỗng là tín hiệu không có lỗi.

## 9. Buffer và thời gian phục hồi

Có thể dùng mô hình ổn định đơn giản:

```text
Tốc độ tăng backlog = tốc độ vào - tốc độ ra
```

Khi tốc độ vào lớn hơn tốc độ ra, thời gian gần đúng tới đầy:

```text
Thời gian tới đầy =
    dung lượng buffer còn sử dụng được / tốc độ tăng backlog
```

Ví dụ cùng cơ sở đo: input 8 MiB/giây, output 5 MiB/giây, buffer trống dùng được 3 GiB. Backlog tăng 3 MiB/giây; 3 GiB bằng 3072 MiB nên thời gian lý thuyết tới đầy là 1024 giây, khoảng 17 phút 4 giây.

Mô hình chưa tính overhead, nén, giới hạn thực, dao động hoặc dữ liệu đang xử lý. Dùng nó để đặt câu hỏi và xác nhận bằng số đo.

Sau khi đích phục hồi, output phải lớn hơn input để backlog giảm:

```text
Thời gian xả gần đúng =
    backlog / (tốc độ ra - tốc độ vào)
```

Chỉ phục hồi output bằng input giữ backlog không tăng thêm nhưng chưa xả dữ liệu cũ. Vì vậy, cần công suất dư cho phục hồi, không chỉ cho trạng thái bình thường.

## 10. Thiết kế cảnh báo có khả năng hành động

| Điều kiện | Hướng xử lý cần gợi ra |
| --- | --- |
| Worker không hoạt động ổn định | Kiểm tra runtime, cấu hình, tài nguyên và rollout |
| Source quan trọng im lặng | Kiểm tra nguồn, mạng, quyền và nhịp hoạt động |
| Lỗi parse tăng sau deploy | Kiểm tra schema và processor liên quan |
| Buffer tăng liên tục | Tìm bottleneck source/processor/output và công suất phục hồi |
| Dữ liệu bị bỏ | Xác định phạm vi, chính sách đầy và khả năng lấy lại |
| Destination từ chối kéo dài | Kiểm tra auth, endpoint, giới hạn và phản hồi lỗi |
| Fixture đầu cuối không đạt | Lần theo ranh giới cuối có bằng chứng |

Ngưỡng cần theo baseline và mức ảnh hưởng. Một buffer 70% không có cùng ý nghĩa khi đang giảm nhanh và khi tăng đều không có đầu ra.

Thông báo nên có pipeline, môi trường, nhánh/component, khoảng thời gian và nơi bắt đầu kiểm tra. Chủ sở hữu cần rõ để lỗi nguồn không chỉ được gửi vòng quanh các nhóm.

Dữ liệu sức khỏe gửi qua cùng output đang lỗi cũng có thể mất. Giữ khả năng kiểm tra tại chỗ hoặc một cơ chế quan sát bổ sung phù hợp.

## 11. Chuẩn bị nâng cấp

### Lập baseline

Ghi phiên bản, cấu hình, throughput, lỗi, buffer, độ trễ đầu cuối và tài nguyên theo một khoảng có hoạt động đại diện.

Một Worker không có input lúc thử không đủ để kiểm tra khả năng xử lý của phiên bản mới.

### Chọn artifact đích

Chọn phiên bản/build xác định sau khi kiểm tra thông tin phát hành và tương thích với những components đang dùng. Với container hoặc package, ghi artifact có thể tái tạo theo cơ chế của tổ chức.

Không để mỗi instance tự lấy một bản khác nhau theo thời điểm khởi động rồi gọi đó là cùng đợt nâng cấp.

### Kiểm tra cấu hình và trạng thái

Nguồn cấu hình có thể khôi phục được; bí mật được tham chiếu đúng; cách di chuyển/giữ buffer hoặc checkpoint được xác nhận theo hỗ trợ.

Disk buffer không tự tồn tại sau mọi kiểu tạo lại container hoặc mất node. Vị trí lưu, quyền và vòng đời storage quyết định một phần khả năng đó.

### Đặt tiêu chí dừng

Ví dụ: crash lặp, dữ liệu quan trọng mất ngoài khoảng dự kiến, output sai metadata, masking không đạt, parse lỗi mới hoặc mức sử dụng tài nguyên tăng không giải thích được.

Đặt tiêu chí trước khi mở rộng để quyết định không phụ thuộc cảm giác sau thay đổi.

## 12. Nâng cấp theo từng nhóm

### Nhóm lab

Chạy bộ fixture qua phiên bản đích, kiểm tra cả dữ liệu giữ, lọc và lỗi. Thử những components tương ứng production, ghi phần chưa đại diện.

### Canary đại diện

Chọn một nhóm nhỏ có đúng loại source/processor/destination và hoạt động thực tế. Nếu fleet có nhiều kiểu runtime hoặc connector, có thể cần canary cho mỗi nhóm khác biệt quan trọng.

### Quan sát đủ chu kỳ

Khoảng quan sát cần đủ cho nguồn theo batch, check/telemetry cập nhật và dữ liệu mới đến đích. Không có một số phút cố định cho mọi pipeline.

### Mở rộng có giới hạn

Xác nhận runtime/cấu hình, sức khỏe theo component và fixture đầu cuối trước đợt tiếp. Ghi nhóm đã đạt, chưa đổi và ngoại lệ có chủ sở hữu.

Nếu dừng rollout, không mặc định những instance đã đổi tự quay về bản trước. Trạng thái thực tế cần được kiểm kê lại.

## 13. Shutdown, drain và rollback

Trước khi dừng Worker, cần hiểu nguồn có thể tạm ngừng hoặc chuyển traffic thế nào, buffer có thể xả theo cơ chế nào và hệ thống triển khai cho phép bao nhiêu thời gian kết thúc.

Không giả định một tín hiệu dừng luôn bảo đảm gửi hết dữ liệu. Một destination chậm có thể khiến drain không hoàn thành trong giới hạn; quyết định cần theo yêu cầu và khả năng runtime.

Rollback cần xác nhận:

- Artifact/cấu hình trước còn khả dụng.
- Phiên bản trước có tương thích với trạng thái đang có không.
- Storage/buffer/checkpoint có thể được dùng theo cách được hỗ trợ.
- Source/destination và quyền vẫn phù hợp.
- Đường xử lý dữ liệu bắt buộc vẫn được giữ.

Không xóa trạng thái runtime như bước mặc định để chữa mọi lỗi. Nó có thể làm mất dữ liệu đang chờ hoặc thay tiến độ đọc.

Sau rollback, kiểm tra phiên bản/cấu hình cùng dữ liệu mới. Quay lại một số phiên bản chưa đủ nếu cấu hình hoặc trạng thái khác trước.

## 14. Kiểm tra mất, lặp và đến muộn

Một lần gửi thành công ở source có thể chỉ xác nhận một chặng. Retry sau phản hồi không rõ có thể gửi lại; dữ liệu cũ xả sau backlog có thể tới muộn.

Với phép thử hữu hạn, có thể giữ event_name và sequence trong log để đối chiếu. Đừng đưa sequence duy nhất vào mọi metric tag để đếm bằng cardinality.

Cần tách:

| Hiện tượng | Câu hỏi |
| --- | --- |
| Bản ghi thiếu | Bị filter chủ đích, còn ở buffer, bị bỏ hay không được source tạo? |
| Bản ghi lặp | Retry, hai tuyến thu hoặc nhiều instance cùng đọc? |
| Bản ghi đến muộn | Buffer, nguồn batch, retry hay timestamp nguồn sai? |
| Output nhiều hơn input | Fan-out/tách record hợp lệ hay bản sao ngoài ý định? |

Các counter mạng không nhất thiết cùng đơn vị với số bản ghi logic. Một batch chứa nhiều logs; retry làm số lần gửi tăng mà số sự kiện nguồn không đổi.

## 15. Hồ sơ triển khai có thể bàn giao

Ví dụ ý định quản lý:

```yaml
deployment_record:
  pipeline: learning-checkout-logs
  env: lab
  owner: observability-team
  worker_artifact: "<ARTIFACT_DA_XAC_NHAN>"
  configuration_revision: "<REVISION>"
  scope: "<NHOM_WORKER>"
  verification:
    - runtime_matches_target
    - configuration_loaded
    - required_sources_active
    - required_destinations_healthy
    - synthetic_records_match_output_contract
    - buffer_and_resource_trends_acceptable
  recovery:
    artifact: "<ARTIFACT_DA_KIEM_CHUNG>"
    configuration: "<CAU_HINH_KHOI_PHUC>"
    state_compatibility: "<DIEU_KIEN_DA_XAC_NHAN>"
```

Không ghi giá trị bí mật vào hồ sơ. Bổ sung query, mốc thời gian, bằng chứng fixture và những khoảng dữ liệu có thể gián đoạn trong thay đổi.

Một báo cáo hoàn tất cần nói cả phần ngoại lệ. “Phần lớn Workers đã nâng” chưa đủ nếu nhóm còn lại phụ trách một nguồn quan trọng.

## 16. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ kiểm tra tiến trình sống | Bỏ qua nguồn/output và dữ liệu sai nghĩa | Giám sát nhiều lớp và fixture đầu cuối |
| Cấu hình lưu được coi là đã triển khai | Runtime tiếp tục chạy bản khác | Đối chiếu trạng thái thực |
| Canary không có traffic đại diện | Lỗi chỉ lộ sau mở rộng | Chọn theo connector và workload |
| Tăng replica được coi là tự có HA | Đọc trùng hoặc nguồn không chuyển được | Thiết kế phân phối cùng trạng thái |
| Buffer còn chỗ nên không theo dõi | Backlog tăng tới giới hạn | Xem tốc độ tăng và tuổi dữ liệu |
| Output bằng input được coi là đã phục hồi | Dữ liệu cũ chưa được xả | Theo dõi công suất dư và backlog |
| Rollback bằng cách xóa state | Mất hoặc đọc lại dữ liệu | Hiểu tương thích/vòng đời trạng thái |
| Khôi phục bằng bypass bỏ xử lý | Vi phạm hợp đồng đầu ra | Giữ chính sách dữ liệu trong đường dự phòng |
| Không thấy trong query được coi là mất gửi | Bỏ qua thời gian/dataset/quyền | Kiểm tra ranh giới cuối có bằng chứng |

## 17. Bài thực hành triển khai và giám sát

Trong môi trường được phép hoặc bằng thiết kế nếu chưa có runtime:

1. Vẽ source–Worker–destination cùng đường quản lý cấu hình.
2. Ghi artifact, revision, bí mật tham chiếu và chủ sở hữu.
3. Kiểm tra tương thích của mọi component quan trọng.
4. Tạo fixture gồm giữ, lọc, che và lỗi schema.
5. Thiết kế các lớp kiểm tra runtime, cấu hình, dòng dữ liệu và đầu cuối.
6. Thực hiện hoặc mô tả một triển khai nhỏ, ghi bằng chứng tại destination.
7. Xây baseline và tiêu chí dừng cho nâng cấp canary.
8. Tính thời gian buffer đầy/xả từ các tốc độ giả định có cùng đơn vị.
9. Mô tả shutdown/drain, rollback và tương thích trạng thái.
10. Viết báo cáo phần hoàn tất, ngoại lệ cùng những giới hạn dữ liệu còn chưa xác nhận.

Bài học hoàn tất khi người học chứng minh được pipeline đang chạy đúng cấu hình và dữ liệu mới đáp ứng hợp đồng tại đích. Triển khai, nâng cấp và giám sát sức khỏe Observability Pipelines cần đi cùng nhau để đường quan sát Datadog vẫn là nguồn bằng chứng đáng tin khi hệ thống thay đổi hoặc gặp sự cố.