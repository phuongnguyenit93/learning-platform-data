# Archive sang lưu trữ đối tượng trên cloud

Một index phục vụ tìm kiếm thường xuyên có thể không cần giữ mọi loại log trong thời gian dài. Tuy nhiên, đội vận hành có thể vẫn cần dữ liệu cũ để điều tra một sự kiện được phát hiện muộn. Archive sang object storage là một cách tách nhu cầu lưu lâu hơn khỏi tập dữ liệu luôn được index để tìm ngay.

Archive cần được thiết kế như một đường dữ liệu hoàn chỉnh: logs nào được chọn, danh tính nào được ghi, object nằm ở đâu, được mã hóa và giữ bao lâu, ai có thể đọc lại, và quá trình phục hồi có đáp ứng nhu cầu hay không.

Bài học trình bày mô hình đó trong Datadog Logs. Các lựa chọn cloud, quyền, lớp lưu trữ và cơ chế đọc lại phải được xác nhận theo site, organization, integration cùng phiên bản đang dùng. Không coi một bucket đã tồn tại là bằng chứng archive hoạt động.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt archive với index và raw backup của nguồn.
- Chọn phạm vi logs cùng đích object storage rõ ràng.
- Tách quyền ghi archive khỏi khả năng đọc và đưa dữ liệu trở lại tìm kiếm.
- Kiểm tra mã hóa, lifecycle, quyền và layout object.
- Xác nhận một record lab thực sự có trong archive.
- Đánh giá thời gian truy xuất cùng các nhóm chi phí.
- Theo dõi đường archive và ghi giới hạn khả năng khôi phục.

Bạn nên hiểu logs đi qua ingestion cùng pipeline trước những chính sách lưu hoặc sử dụng tương ứng. Bài học không yêu cầu tạo tài nguyên cloud hay thay quyền trên một tài khoản thật.

## 2. Archive nằm ở đâu trong vòng đời logs?

Có thể hình dung:

```mermaid
flowchart LR
    A[Nguồn và collector] --> B[Datadog ingestion]
    B --> C[Pipeline xử lý logs]
    C --> D[Index theo chính sách]
    C --> E[Lựa chọn archive theo cấu hình]
    E --> F[Object storage cloud]
    F --> G[Đọc lại / phục hồi theo cơ chế được hỗ trợ]
    G --> H[Tập dữ liệu có thể tìm theo phạm vi được tạo]
```

Sơ đồ biểu diễn trách nhiệm, không phải cam kết mọi nhánh đã được bật. Phải cấu hình và kiểm chứng archive riêng.

### Không index không có nghĩa không archive

Một record bị loại khỏi index có thể vẫn được archive nếu phạm vi và đường dữ liệu đó đã được cấu hình phù hợp.

Ngược lại, nếu record bị loại tại nguồn trước khi gửi, archive phía Datadog không có dữ liệu để ghi. Bật archive hôm nay cũng không tự truy hồi những logs trước đây chưa từng vào đường archive.

### Archive không mặc định là raw trước mọi xử lý

Dữ liệu archive có thể phản ánh những biến đổi của luồng xử lý tương ứng. Nếu pipeline đã chuẩn hóa, đổi hoặc loại một field, không nên mặc định archive còn bản raw trước thay đổi đó.

Kiểm tra nội dung object mẫu và hợp đồng dữ liệu. Điều này quan trọng với timestamp, service, trace context và thông tin đã được che.

## 3. Chọn phạm vi cần archive

Viết nhu cầu trước khi cấu hình:

```text
Những service hoặc source nào cần giữ?
Môi trường nào thuộc phạm vi?
Cần những loại sự kiện và ngữ cảnh nào?
Bao lâu sau sự kiện có thể cần tìm lại?
Ai có quyền sử dụng và ai quản lý đường archive?
Thời gian chờ truy xuất có thể chấp nhận là bao nhiêu?
```

Không chỉ chọn error nếu cuộc điều tra muộn còn cần những record hoạt động liên quan. Cũng không mặc định giữ mọi dữ liệu lâu hơn là tốt hơn.

Tập dữ liệu phải đáp ứng những yêu cầu đã được tổ chức xác nhận về mục đích, thời gian giữ và quyền truy cập. Bài học không đưa ra một thời hạn chung cho mọi loại logs.

### Filter dựa trên dữ liệu ở điểm lựa chọn

Nếu dùng env, service hoặc source, kiểm tra giá trị thực tế sau xử lý theo cơ chế archive. Field đổi trong pipeline có thể làm filter không còn chọn nguồn mong muốn.

Với nhiều archive, kiểm tra cơ chế thứ tự và điều kiện routing. Không mặc định một record được sao chép vào mọi đích cùng khớp. Khi dùng định tuyến theo thứ tự, thiết kế ưu tiên cụ thể trước phạm vi rộng theo chính sách.

## 4. Chọn đích object storage

Các nền tảng object storage thường gặp trong những cơ chế archive được hỗ trợ có thể gồm Amazon S3, Azure Blob Storage và Google Cloud Storage. Cần xác nhận khả năng cụ thể cho organization cùng site trước khi triển khai.

| Nền tảng minh họa | Cấu trúc đích cần xác định |
| --- | --- |
| Amazon S3 | Account, bucket và prefix theo cấu hình |
| Azure Blob Storage | Subscription hoặc phạm vi tài khoản phù hợp, storage account, container và đường dẫn |
| Google Cloud Storage | Project, bucket và prefix theo cấu hình |

Tên đích cần đủ rõ để phân biệt lab, môi trường và người phụ trách. Ví dụ một prefix logic:

```text
datadog/production/
```

Đây là minh họa phạm vi, không phải một tài nguyên đã được tạo hoặc một layout bắt buộc của Datadog.

### Vùng cloud và site không tự đồng nhất

Ứng dụng, Datadog site và object storage có thể ở những vị trí khác nhau theo thiết kế. Cần kiểm tra hỗ trợ, đường dữ liệu, độ trễ, phí chuyển dữ liệu và yêu cầu nội bộ.

Không chọn đích chỉ theo vị trí ứng dụng rồi suy ra mọi điều kiện đã được đáp ứng. Cũng không coi một lựa chọn vùng là bảo đảm cho mọi yêu cầu dữ liệu của tổ chức.

## 5. Danh tính ghi và danh tính đọc lại

Đường archive cần cơ chế xác thực cloud được Datadog cùng provider hỗ trợ. Tùy nền tảng, có thể liên quan role, service account hoặc principal theo integration.

Không mặc định ba cloud dùng cùng một kiểu file key hoặc cùng cách cấp quyền.

### Các nhóm quyền cần thiết kế

| Nhu cầu | Khả năng cần xác nhận |
| --- | --- |
| Ghi archive | Ghi object vào đúng phạm vi đích |
| Kiểm tra đích | Đọc metadata hoặc liệt kê theo yêu cầu integration |
| Đọc lại | Đọc những object cần cho quá trình tìm hoặc phục hồi |
| Dùng khóa mã hóa | Những thao tác khóa tương ứng với ghi và đọc theo cấu hình |
| Quản lý vòng đời | Ai được đổi lifecycle, retention hoặc xóa object |

Tên action và tài nguyên chính xác cần theo provider cùng hướng dẫn integration hiện hành. Không sao chép một policy rộng cho toàn account chỉ để thử kết nối.

### Ghi thành công chưa chứng minh đọc lại được

Danh tính hoặc đường xử lý phục hồi có thể cần quyền khác. Một lỗi đọc lại có thể đến từ quyền đọc object, quyền dùng khóa, trạng thái lớp lưu hoặc phạm vi path.

Kiểm thử cả hai nhu cầu trong phạm vi được phép. Đừng chờ tới một incident cũ mới biết archive chỉ ghi được mà chưa có phương án đọc.

### Bucket không cần công khai

Quyền ghi và đọc nên gắn với những danh tính được thiết kế. Không mở public access để khắc phục lỗi danh tính chưa được khoanh vùng.

Không đưa credential cloud, API key Datadog hoặc khóa giải mã vào tên object, query, ticket hay fixture.

## 6. Mã hóa và khóa là một phần của khả năng phục hồi

Object có thể được bảo vệ theo các cơ chế mà cloud và integration hỗ trợ. Nếu dùng khóa được quản lý theo chính sách riêng, phải tính cả quyền sử dụng và vòng đời khóa.

Các câu hỏi cần có:

- Dữ liệu được mã hóa theo cấu hình nào?
- Danh tính ghi có quyền thao tác cần thiết không?
- Danh tính đọc lại có quyền tương ứng không?
- Nếu đổi, vô hiệu hoặc xóa khóa thì archive cũ còn đọc được không?
- Bằng chứng kiểm tra giải mã được lưu ở đâu theo chính sách?

Object vẫn tồn tại không đồng nghĩa dữ liệu còn có thể sử dụng. Mất quyền hoặc mất khả năng dùng khóa có thể làm quá trình phục hồi thất bại.

Không ghi một giá trị khóa vào cấu hình mẫu để thử. Sử dụng cơ chế quản lý danh tính và khóa được hỗ trợ của môi trường.

## 7. Prefix, layout và định dạng object

Archive thường gom nhiều record thành object theo cơ chế sản phẩm, có thể dùng nén và layout phân vùng tương ứng. Một record không nhất thiết tương đương một object.

Trước khi phụ thuộc vào đích, kiểm tra:

- Root hoặc prefix mà cấu hình archive sử dụng.
- Những object được tạo bởi đúng đường dữ liệu.
- Định dạng, nén và cách đọc phù hợp.
- Trường nào còn trong record đã archive.
- Quy tắc thời gian trong layout nếu có.

Không tự suy đường object từ ngày sự kiện hoặc ngày gửi khi chưa xác nhận cách sản phẩm tổ chức. Dữ liệu đến muộn có thể làm việc tìm theo thời gian cần thêm chú ý.

### Giữ cấu trúc có thể được cơ chế đọc lại nhận diện

Đừng tùy ý đổi tên, di chuyển hoặc viết lại các object trong một archive đang được sử dụng nếu chức năng đọc lại phụ thuộc layout đó.

Nếu cần chuyển dữ liệu hoặc thay đích, kiểm tra cơ chế hỗ trợ và tác động với dữ liệu lịch sử. Một công cụ cloud đọc được object không tự chứng minh Datadog có thể tìm lại theo cấu trúc mới.

## 8. Lifecycle: thời gian giữ và lớp lưu trữ

Object storage có thể hỗ trợ lifecycle để chuyển lớp hoặc xóa dữ liệu theo điều kiện. Đây là chính sách khác với retention của index Datadog.

Cần ghi rõ:

```text
Thời gian cần giữ dữ liệu.
Mốc thời gian mà lifecycle dựa vào.
Lớp lưu ban đầu và các bước chuyển.
Độ trễ hoặc bước restore trước khi đọc nếu có.
Điều kiện xóa.
Người có quyền thay đổi.
```

### Tuổi object khác tuổi sự kiện

Một object mới được tạo có thể chứa log có timestamp cũ. Lifecycle theo thời gian tạo object không tự tương đương chính sách giữ tính từ lúc sự kiện xảy ra.

Nếu yêu cầu có điều kiện chặt về thời gian dữ liệu, phải kiểm tra cách batching và timestamp thực tế đáp ứng điều kiện đó.

### Lớp rẻ hơn có thể có đánh đổi truy xuất

Một lớp lưu cần restore hoặc có độ trễ đọc khác có thể không sẵn sàng ngay cho rehydration. Xác nhận cơ chế Datadog hỗ trợ trạng thái cùng lớp lưu đó.

Không chọn chỉ theo chi phí lưu mỗi đơn vị. Hãy tính cả thời gian, thao tác và chi phí khi cần tìm lại.

### Tính bất biến hoặc khóa lưu giữ

Nếu dùng cơ chế hạn chế xóa hoặc thay object, đánh giá hệ quả cùng quyền quản trị trước khi áp dụng. Nó có thể ảnh hưởng cách xử lý dữ liệu và việc dọn lab.

Không bật theo thói quen cho một thử nghiệm khi chưa xác định mục đích và phạm vi tài nguyên.

## 9. Quy trình cấu hình ở mức có thể kiểm chứng

### Bước 1: xác nhận nguồn và chính sách

Chọn filter logs, dữ liệu sau pipeline cần giữ và thời gian sử dụng. Ghi người phụ trách.

### Bước 2: chuẩn bị đích cloud

Xác định tài nguyên, prefix, vùng, mã hóa và lifecycle phù hợp. Giữ lab tách khỏi phạm vi dữ liệu dùng chung khi có thể.

### Bước 3: thiết lập danh tính theo integration

Cấp đúng quyền cần thiết cho ghi và phương án đọc lại. Kiểm tra cả các lớp policy liên quan nếu dùng cross-account hoặc khóa riêng.

### Bước 4: tạo cấu hình archive trong Datadog

Dùng chức năng archive của organization, chọn cloud integration cùng đích đã xác nhận, filter và thứ tự theo thiết kế. Không mặc định một cloud connection đã tồn tại có đủ quyền cho mọi prefix.

### Bước 5: thử đường dữ liệu thật

Tạo một ít record lab từ nguồn đã thu thập, không chỉ tự upload một file bằng tài khoản cá nhân. Cần chứng minh chính đường Datadog archive ghi được.

### Bước 6: kiểm tra object và nội dung

Xác nhận object mới chứa record thử cùng những field quan trọng sau xử lý. Sau đó kiểm tra khả năng đọc hoặc phục hồi theo phạm vi đã thiết kế.

Tên thao tác giao diện và schema cấu hình phụ thuộc khả năng thực tế. Chọn theo đúng sản phẩm cùng phiên bản thay vì dựng URL hoặc payload API bằng phỏng đoán.

## 10. Một probe nhỏ cho archive lab

Giả định có nguồn lab mà metadata đã được chuẩn hóa thành service `archive-lab` và env `lab`, và archive filter chọn phạm vi đó.

Payload giả có thể gồm:

```json
{
  "message": "archive-check-001 verification event",
  "lab_event_id": "archive-check-001",
  "level": "info",
  "operation": "archive_verification"
}
```

Dùng timestamp mới theo cách logging của nguồn và ghi lại khoảng UTC. Các field trong ví dụ không tự trở thành metadata chuẩn nếu pipeline của bạn chưa cấu hình; phải xác nhận record thực tế.

Không đưa secret hoặc dữ liệu người dùng thật vào probe.

### Kiểm tra theo ba chặng

| Chặng | Bằng chứng |
| --- | --- |
| Nguồn và ingestion | Record đã tạo, collector đọc và có bằng chứng phù hợp về đường gửi |
| Lựa chọn archive | Filter cùng giá trị sau pipeline chọn đúng record |
| Object storage | Object mới của đúng đích chứa record có dấu mốc |

Archive có thể ghi theo lô và có độ trễ. Không yêu cầu ngay một object riêng cho một probe. Chờ theo cơ chế được hỗ trợ và kiểm tra lỗi nếu vượt kỳ vọng đã xác định.

Một object mới có dung lượng khác 0 chưa đủ; nó có thể chứa dữ liệu nguồn khác. Cần xác nhận dấu mốc hoặc nội dung đại diện đúng phạm vi.

## 11. Đọc object mẫu để xác nhận hợp đồng dữ liệu

Dùng công cụ được phép và danh tính phù hợp trong môi trường kiểm tra. Đọc theo định dạng cùng cơ chế nén của archive.

Đối chiếu:

- Timestamp sự kiện và múi giờ.
- Service, source, env hoặc những field định tuyến quan trọng.
- Message và dấu mốc probe.
- Request hoặc trace context cần giữ, nếu thuộc phạm vi.
- Những field đã chuẩn hóa hoặc chuyển đơn vị.
- Giá trị nhạy cảm thử đã được loại theo chính sách.

Đừng giả định object là bản raw của file nguồn. So với hợp đồng output đã thiết kế, đồng thời ghi những biến đổi đã xảy ra.

Nếu một field đã bị mất trước archive, việc chỉ tăng thời gian giữ object không khôi phục field đó.

## 12. Kiểm tra phương án tìm lại

Ghi được dữ liệu là một nửa bài toán. Cần diễn tập phương án đọc lại bằng một khoảng nhỏ theo khả năng sản phẩm.

Những điều cần xác nhận:

- Có thể xác định archive và phạm vi thời gian chứa dữ liệu không?
- Danh tính có đọc cùng giải mã được object không?
- Trạng thái lớp lưu có cần bước restore không?
- Cơ chế tìm hoặc rehydration được hỗ trợ có nhận diện dữ liệu không?
- Tập dữ liệu phục hồi có thể được người có trách nhiệm truy vấn không?
- Thời gian cùng mức sử dụng có phù hợp nhu cầu không?

Không mặc định một thao tác đọc cloud bằng tài khoản cá nhân chứng minh đường rehydration của Datadog hoạt động. Hai danh tính và cơ chế có thể khác nhau.

Một lần phục hồi mẫu thành công hỗ trợ khả năng của phạm vi đó. Nó không chứng minh mọi object, mọi năm dữ liệu hoặc mọi lớp lưu đều sẵn sàng.

## 13. Theo dõi archive theo hoạt động kỳ vọng

Các tín hiệu cần xem xét theo khả năng triển khai:

- Lỗi ghi hoặc xác thực mới.
- Object mới trong những khoảng có dữ liệu được kỳ vọng.
- Thay đổi bất thường về số object hoặc khối lượng.
- Đích, prefix hoặc policy bị đổi.
- Lỗi dùng khóa hoặc quyền đọc lại.
- Kết quả các lần diễn tập phục hồi.

### Không có object mới cần bối cảnh

Một nguồn ít hoạt động có thể không tạo dữ liệu trong khoảng đó. Không có object mới không tự chứng minh archive hỏng.

Đối chiếu với lượng logs đầu vào thuộc filter và cơ chế batching. Tương tự, object mới liên tục không tự chứng minh nguồn quan trọng nhất vẫn được chọn.

Theo dõi theo nhóm nguồn và nhu cầu, không chỉ tổng dung lượng bucket.

## 14. Bảng khoanh vùng lỗi

| Hiện tượng | Kiểm tra tiếp |
| --- | --- |
| Không có object mới | Filter, dữ liệu đầu vào, đích, batching và lỗi ghi |
| Bucket đúng nhưng prefix khác | Cấu hình archive có hiệu lực và layout được sản phẩm tạo |
| Ghi bị từ chối | Danh tính, policy tài nguyên, phạm vi path và quyền khóa nếu có |
| Object có nhưng không thấy probe | Filter, timestamp, batch khác, nội dung sau pipeline |
| Đọc cloud được nhưng không phục hồi được | Danh tính đọc của luồng phục hồi, layout, định dạng và hỗ trợ sản phẩm |
| Dữ liệu cũ không đọc được | Lifecycle, trạng thái lớp lưu, khóa và quyền còn hiệu lực |
| Archive trống với một loại log | Nguồn bị loại trước ingestion hoặc không còn khớp filter |
| Mức sử dụng tăng nhanh | Filter rộng, logs trùng, debug, nhiều nguồn và hoạt động đọc lại |
| Log đã index nhưng không có archive | Hai chính sách khác nhau; kiểm tra cấu hình archive riêng |

Không xử lý lỗi quyền bằng cách mở bucket công khai. Không chuyển hoặc đổi tên dữ liệu chỉ để thử khi chưa biết cơ chế đọc lại phụ thuộc layout nào.

## 15. Chi phí gồm nhiều nhóm khác nhau

Lập kế hoạch theo:

```text
Dữ liệu đi qua Datadog theo sản phẩm.
Khối lượng và số object lưu trên cloud.
Các thao tác ghi, liệt kê và đọc.
Chuyển dữ liệu theo đường mạng liên quan.
Chuyển lớp hoặc restore nếu có.
Hoạt động scan, rehydration và tập tìm kiếm được tạo theo cơ chế sử dụng.
Công việc quản trị cùng kiểm tra phục hồi.
```

Cách tính cụ thể phụ thuộc provider, lớp lưu, sản phẩm và điều khoản. Bài học không đưa ra giá hoặc một tỷ lệ tiết kiệm chung.

Archive có thể giúp tách nhu cầu lưu khỏi index thường xuyên, nhưng tổng chi phí còn phụ thuộc tần suất cần tìm lại. Một đích có giá lưu thấp có thể không phù hợp nếu phải phục hồi rất thường xuyên hoặc cần phản ứng ngay.

Đo một workload đại diện và một lần đọc lại nhỏ. Đừng chỉ so dung lượng raw của file nguồn với con số lưu object đã nén rồi kết luận toàn bộ hiệu quả.

## 16. Thay filter, đích hoặc lifecycle cần ghi mốc

### Thay filter

Dữ liệu mới có thể được chọn khác. Dữ liệu cũ chưa từng archive không tự xuất hiện chỉ vì filter được mở rộng.

### Thay đích hoặc prefix

Lịch sử có thể nằm ở đích cũ còn dữ liệu mới sang đích mới. Ghi mốc cùng nguồn để người điều tra biết phải tìm ở đâu.

### Thay lifecycle hoặc khóa

Có thể ảnh hưởng khả năng đọc hoặc xóa dữ liệu cũ theo cơ chế cloud. Xác nhận phạm vi áp dụng và diễn tập những phần quan trọng trước khi dựa vào phương án mới.

Không dọn object ở prefix dùng chung chỉ để kết thúc một lab. Chỉ xử lý tài nguyên lab thuộc phạm vi đã được xác định và còn cần giữ gì theo chính sách.

## 17. Tình huống: index không giữ info nhưng archive cần giữ

Một nhóm giữ error trong index để tìm nhanh, còn info hoạt động được loại khỏi index theo thiết kế. Archive được cấu hình cho tập logs production cần điều tra dài hơn.

Để xác nhận đúng:

1. Chọn một info record lab phù hợp với chính sách archive đã thiết kế.
2. Xác nhận nó tới đường ingestion và được xử lý đúng.
3. Xác nhận việc không có trong index là kết quả exclusion dự kiến.
4. Tìm record trong object archive mới theo cơ chế và khoảng thời gian phù hợp.
5. Kiểm tra những field cần cho điều tra vẫn còn.
6. Diễn tập đọc lại nhỏ nếu đó là yêu cầu sử dụng.

Không dùng việc tìm kiếm index trống để kết luận archive cũng trống. Cũng không dùng object mới như bằng chứng record cụ thể đã được giữ nếu chưa đọc nội dung hoặc có bằng chứng tương đương.

## 18. Mẫu thiết kế archive

```text
Mục đích và người phụ trách:
Nguồn / env / service thuộc phạm vi:
Filter và thứ tự nếu có:
Những xử lý xảy ra trước archive:

Cloud / account hoặc project:
Bucket hoặc container / prefix:
Vùng và đường dữ liệu:
Danh tính ghi:
Danh tính hoặc cơ chế đọc lại:
Phạm vi quyền:
Mã hóa và quản lý khóa:

Lifecycle, mốc tuổi và thời gian giữ:
Lớp lưu và điều kiện đọc:
Layout / định dạng đã xác nhận:

Probe và khoảng UTC:
Object cùng nội dung đã kiểm tra:
Kết quả đọc lại hoặc phục hồi mẫu:
Những nhóm chi phí đã đánh giá:
Giới hạn và mốc cần thử lại:
```

Không điền giá trị key hoặc token vào biểu mẫu. Dùng tham chiếu để người có quyền tìm cấu hình tương ứng.

## 19. Bài tập thực hành tư duy

Một archive ghi được object vào bucket. Sau vài tháng, lifecycle chuyển chúng sang lớp cần restore. Key mã hóa bị đổi quyền. Nhóm vận hành chỉ lưu một link saved view và tin rằng mọi logs cũ có thể tìm ngay. Một số source mới còn dùng env khác filter archive.

Hãy trả lời:

1. Những giả định nào chưa được kiểm chứng về đọc lại?
2. Vì sao ghi object thành công không bảo đảm giải mã cùng phục hồi được?
3. Saved view giữ được gì và không giữ gì?
4. Thay env ảnh hưởng phạm vi archive thế nào?
5. Cần một diễn tập nhỏ với những bước nào?
6. Phải ghi mốc, quyền và lifecycle ra sao để điều tra dữ liệu cũ?
7. Những nhóm chi phí nào cần tính ngoài dung lượng lưu?
8. Có thể khôi phục logs chưa từng khớp archive chỉ bằng mở rộng filter hôm nay không?

Bài làm đạt yêu cầu khi tách ghi, lưu, đọc và khả năng tìm kiếm; không coi bucket có dữ liệu là phương án phục hồi đã hoàn tất.

## 20. Tự kiểm tra

1. Archive khác index về mục đích cùng cách sử dụng như thế nào?
2. Vì sao archive không mặc định là raw backup của mọi nguồn?
3. Quyền ghi và quyền đọc lại cần được kiểm tra riêng ra sao?
4. Vòng đời khóa mã hóa có thể ảnh hưởng dữ liệu vẫn tồn tại thế nào?
5. Tuổi object khác tuổi sự kiện ở điểm nào?
6. Vì sao cần giữ layout mà cơ chế phục hồi hỗ trợ?
7. Một probe archive thành công cần có những bằng chứng nào?
8. Không có object mới và có object mới đều cần bối cảnh gì?
9. Khi đổi filter, đích hoặc lifecycle, lịch sử cần được ghi nhận thế nào?

Hãy trả lời bằng một nguồn log, một đích lưu và một phép đọc lại cụ thể. Archive có giá trị vận hành khi dữ liệu được chọn đúng, giữ đúng và thực sự sử dụng lại được trong điều kiện đã thiết kế.
