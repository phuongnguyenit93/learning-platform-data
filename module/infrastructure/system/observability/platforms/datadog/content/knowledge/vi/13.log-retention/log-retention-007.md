# Rehydrate dữ liệu và sử dụng historical view

Một sự cố có thể được phát hiện sau khi logs không còn trong tập tìm kiếm thường xuyên. Nếu những bản ghi đó đã được archive đúng và còn khả dụng, có thể dùng quy trình rehydration được Datadog hỗ trợ để đưa một tập dữ liệu trở lại phạm vi phân tích.

Historical view là ngữ cảnh để làm việc với dữ liệu lịch sử được phục hồi theo khả năng sản phẩm. Điều cần kiểm soát là archive nào được đọc, khoảng nào được chọn, điều kiện nào giới hạn bản ghi và view tồn tại trong phạm vi nào.

Rehydrate không tạo lại sự kiện ứng dụng, không khôi phục nội dung đã bị loại trước archive và không tự mở lại mọi logs từng được tạo. Bài học hướng dẫn một quy trình có phạm vi, bằng chứng và giới hạn rõ ràng.

## 1. Phân biệt ba cách dùng dữ liệu cũ

| Cách | Nguồn dữ liệu | Điều cần hiểu |
| --- | --- | --- |
| Query dữ liệu còn khả dụng | Dataset/index hoặc lớp dữ liệu đang có khả năng truy vấn | Không nhất thiết cần rehydrate |
| Rehydrate từ archive | Dữ liệu archive hợp lệ còn được giữ | Cần chọn và phục hồi theo cơ chế hỗ trợ |
| Đọc lại/gửi lại từ nguồn ban đầu | File, cloud stream hoặc hệ thống nguồn | Là một đường xử lý khác với rehydration archive |

Flex Logs hoặc một lớp truy vấn khác không nên được đồng nhất với archive. Nếu dữ liệu đã query được theo lớp đó, cần dùng khả năng tương ứng thay vì mặc định phải phục hồi từ object storage.

Một file logs raw từ cloud cũng không tự là một Datadog Archive tương thích. Quy trình rehydration cần đúng nguồn/schema đã được hệ thống hỗ trợ.

## 2. Mô hình từ archive đến historical view

```mermaid
flowchart LR
    A[Archive còn dữ liệu hợp lệ] --> S[Chọn nguồn, thời gian và điều kiện]
    S --> J[Quy trình đọc/quét và phục hồi]
    J --> H[Historical view hoặc phạm vi truy vấn được tạo]
    H --> Q[Query và điều tra dữ liệu lịch sử]
    Q --> R[Kết quả, giới hạn và vòng đời view]
```

Mỗi mũi tên cần điều kiện:

- Archive phải có đúng bản ghi.
- Danh tính xử lý phải đọc được dữ liệu.
- Cấu hình/quy trình phải được hỗ trợ.
- Công việc phục hồi phải hoàn thành ở mức đủ dùng.
- Query phải chọn đúng view, thời gian và schema lịch sử.

Tạo yêu cầu phục hồi thành công chưa có nghĩa dữ liệu đã sẵn sàng để phân tích.

## 3. Khi nào nên rehydrate?

Các tình huống có thể phù hợp:

- Điều tra một request hoặc nhóm lỗi ngoài khoảng dữ liệu đang query được.
- Bổ sung bằng chứng cho một sự cố cũ khi archive còn đúng phạm vi.
- So sánh một giai đoạn đã qua với thay đổi triển khai được phát hiện sau đó.
- Kiểm chứng đường lưu/đọc archive bằng một tập lab nhỏ.

Trước khi bắt đầu, xác nhận dữ liệu không đã sẵn có trong một dataset khác. Phục hồi toàn bộ một khoảng lớn khi chỉ cần một service có thể tạo công việc và sử dụng không cần thiết.

### Viết câu hỏi trước phạm vi

Một yêu cầu rõ:

```text
Cần đọc logs của checkout production trong khoảng liên quan đến
một deployment đã xác định để kiểm tra timeout và retry.
```

Yêu cầu “lấy lại mọi logs tháng trước để xem” chưa giúp chọn phạm vi hoặc tiêu chí hoàn tất.

## 4. Điều kiện đầu vào

### 4.1. Archive có đúng dữ liệu

Cần biết archive filter trước đây đã chọn những logs nào. Nếu success logs bị loại trước archive, rehydrate không tạo được bối cảnh thành công từ nguồn đó.

Nếu một trường đã bị che trước khi ghi archive, không kỳ vọng phục hồi giá trị gốc. Nếu logs bị Agent loại trước intake, archive phía sau không có bản sao theo tuyến này.

### 4.2. Dữ liệu còn tồn tại

Kiểm tra lifecycle nơi lưu, phạm vi object và các thay đổi storage liên quan. Dữ liệu đã bị xóa hoặc không còn truy cập không tự trở lại vì cấu hình archive vẫn có tên trong Datadog.

Lớp lưu trữ có thể có điều kiện hoặc độ trễ đọc riêng. Cần xem trạng thái thực tế theo nhà cung cấp và cấu hình đang dùng.

### 4.3. Quyền và cơ chế bảo vệ

Quyền ghi archive không tự là quyền đọc để phục hồi. Có thể cần quyền liệt kê/đọc đúng phạm vi, quyền liên quan giải mã và quyền sử dụng chức năng historical view.

Danh tính người khởi tạo yêu cầu và danh tính hệ thống đọc archive có thể là hai chủ thể khác nhau. Khi lỗi, xác định chủ thể cùng hành động thất bại thay vì mở rộng mọi quyền.

### 4.4. Khả năng sản phẩm và tài khoản

Xác nhận archive, quy trình rehydration, thời gian khả dụng của view và các thao tác query cần thiết được hỗ trợ trong tài khoản. Không lấy ví dụ của một môi trường khác làm giả định về giới hạn hoặc lựa chọn của mình.

## 5. Chọn đúng archive

Một tổ chức có thể có nhiều archive theo môi trường, cloud account, nguồn hoặc giai đoạn chuyển đổi.

Ghi lại:

| Mục | Nội dung |
| --- | --- |
| Archive | Định danh cấu hình đang dùng |
| Nguồn lịch sử | Service/source/env và phạm vi tài nguyên |
| Đích | Bucket/container/prefix hoặc phạm vi tương ứng |
| Khoảng hiệu lực | Giai đoạn archive đó nhận dữ liệu |
| Bộ lọc cũ | Những nhóm logs được chọn vào archive |
| Chủ sở hữu | Nhóm quản lý cấu hình và nơi lưu |
| Trùng lặp | Có archive khác cùng giữ một tập sự kiện không? |

Sau khi chuyển tuyến, dữ liệu trước và sau có thể nằm ở những archive khác nhau. Một archive mới hoạt động hôm nay không tự chứa lịch sử của archive cũ.

### Tránh phục hồi trùng

Nếu hai archive giữ cùng logs, chọn cả hai có thể tạo bản sao trong tập phân tích tùy quy trình. Cần biết mức chồng lấn, không mặc định hệ thống tự dedup theo message.

## 6. Chọn cửa sổ thời gian

### 6.1. Bắt đầu từ mốc có bằng chứng

Dùng thời điểm sự cố, deployment, trace hoặc sự kiện liên quan. Thêm bối cảnh trước/sau đủ để giải thích diễn biến và độ trễ có thể có.

Không chọn một tháng chỉ vì chưa biết chính xác từng giây. Có thể bắt đầu bằng phạm vi hợp lý rồi mở rộng khi câu hỏi yêu cầu.

### 6.2. Phân biệt event time và thời điểm archive được ghi

Một log xảy ra lúc 10:00 nhưng được forward muộn có thể vào object sau đó. Tên object hoặc thời gian tạo object không luôn là cách trực tiếp để chọn chính xác event time.

Dùng cơ chế chọn thời gian của công cụ và hiểu mốc nó áp dụng. Xác nhận phạm vi được quét/khôi phục, đặc biệt khi có backlog hoặc đồng hồ nguồn lệch.

### 6.3. Timezone phải được ghi rõ

Ghi thời điểm bằng UTC hoặc offset rõ để người khác tái hiện. Múi giờ hiển thị khác không tự là dữ liệu sai; nhưng timestamp đã parse sai từ đầu vẫn có thể tồn tại trong archive.

Rehydrate không tự sửa mọi lỗi thời gian lịch sử. Nếu cần xử lý lại, phải xác định công cụ và semantics thực tế của quy trình.

## 7. Chọn query phục hồi đủ tập trung

Một phạm vi minh họa:

```text
service:checkout-api env:prod
```

Nếu một thuộc tính đã có trong dữ liệu archive và được query hỗ trợ, có thể thu hẹp tiếp bằng route, request ID hoặc sự kiện:

```text
service:checkout-api env:prod @request_id:"incident-demo-001"
```

Các giá trị là ví dụ. Cần dùng schema lịch sử thực tế, không chỉ schema đang chạy hôm nay.

### 7.1. Không lọc quá sớm mất bối cảnh

Nếu chỉ phục hồi `status:error`, có thể mất logs thành công, retry hoặc thay đổi trạng thái cần để hiểu kết quả cuối của request.

Chọn phạm vi theo câu hỏi. Một lượt tìm request cụ thể có thể cần mọi log liên quan của request, không chỉ mức error.

### 7.2. Bộ lọc hẹp chưa chắc giảm mọi lượng quét tương ứng

Tùy cách dữ liệu archive được tổ chức và công cụ hoạt động, hệ thống có thể phải đọc/quét một lượng dữ liệu để tìm tập khớp nhỏ.

Không ước lượng chỉ từ số log cuối cùng muốn lấy. Kiểm tra thông tin phạm vi, ước lượng và sử dụng thực tế nếu được cung cấp.

### 7.3. Tên service cũ có thể khác hiện tại

Một service đổi tên hoặc pipeline đổi mapping có thể làm query hiện tại không khớp dữ liệu cũ. Xem danh mục thay đổi và ví dụ archive khi có quyền, giữ bằng chứng về tên ở thời kỳ điều tra.

Không sửa lịch sử trong cách diễn giải chỉ để mọi thứ khớp tên hiện nay.

## 8. Khởi tạo historical view

Theo khả năng giao diện/API được hỗ trợ, quy trình thường cần xác định archive, khoảng thời gian, điều kiện và phạm vi dữ liệu được tạo để query.

Đặt tên có mục đích, chẳng hạn:

```text
checkout-timeout-investigation-<period>
```

Không đưa thông tin nhạy cảm hoặc khóa vào tên view. Tên nên đủ để biết chủ đề và khoảng mà không cần mở mọi cấu hình.

Cần ghi:

- Người/nhóm chịu trách nhiệm.
- Câu hỏi điều tra.
- Nguồn, thời gian và query.
- Thời gian khả dụng/vòng đời được chọn theo khả năng thực tế.
- Tiêu chí biết công việc đã đủ dữ liệu.
- Các quyền truy cập cần thiết.

Không hứa một historical view tồn tại vô hạn. Vòng đời của view và vòng đời object archive cần được quản lý riêng.

## 9. Theo dõi công việc phục hồi

Một quy trình có thể có giai đoạn chờ, đọc/quét, xử lý và sẵn sàng/thất bại theo trạng thái mà sản phẩm cung cấp.

### 9.1. Yêu cầu đã tạo khác dữ liệu đã sẵn sàng

Không chạy một query rỗng ngay sau khi khởi tạo rồi kết luận archive không có logs. Kiểm tra trạng thái công việc và lỗi trước.

Nếu dữ liệu được cung cấp theo tiến độ hoặc nhiều phần, cần biết khi nào tập đủ cho câu hỏi và khi nào kết quả chỉ tạm thời.

### 9.2. Lỗi cần phân loại theo chặng

| Nhóm lỗi | Cần kiểm tra |
| --- | --- |
| Chọn sai nguồn/phạm vi | Archive, khoảng hiệu lực và filter |
| Không đọc được object | Quyền, dữ liệu còn tồn tại, đường truy cập |
| Không giải mã được | Cơ chế khóa và quyền liên quan |
| Định dạng/cấu hình không phù hợp | Archive schema, khả năng công cụ và thay đổi nguồn |
| Tài nguyên hoặc giới hạn công việc | Khả năng/quota/cấu hình theo tài khoản |
| View sẵn sàng nhưng query rỗng | Dataset, thời gian, query, schema và quyền xem |

Không tạo nhiều công việc trùng nhau chỉ vì một công việc chưa hoàn tất. Việc đó có thể tăng dữ liệu/công việc mà không sửa nguyên nhân.

### 9.3. Ghi phạm vi đã hoàn thành

Một kết quả có thể chỉ bao phủ một phần nếu có lỗi hoặc giới hạn. Báo cáo phải nói dữ liệu nào đã có bằng chứng, thay vì ghi chung “đã khôi phục toàn bộ”.

## 10. Query đúng historical view

Sau khi dữ liệu sẵn sàng:

1. Chọn historical view/dataset đích trong khả năng query tương ứng.
2. Chọn cửa sổ chứa event time lịch sử.
3. Bắt đầu với query đã dùng để phục hồi hoặc phạm vi tương đương.
4. Mở một log đại diện và xác nhận nguồn/thời gian.
5. Sau đó thêm filter hoặc group theo câu hỏi điều tra.

Một view có dữ liệu cũ không có nghĩa nó sẽ xuất hiện trong cửa sổ “15 phút gần nhất” của hôm nay. Thời điểm phục hồi không nên bị nhầm với thời điểm sự kiện.

### Những đối chiếu cần có

| Thuộc tính | Điều cần xác nhận |
| --- | --- |
| Service/env | Đúng phạm vi lịch sử |
| Timestamp | Phản ánh mốc nguồn đã được lưu |
| Event/request ID | Khớp dấu nhận diện cần tìm |
| Metadata | Host/container/version của thời kỳ đó, nếu có |
| Nội dung | Không bị diễn giải như schema mới khi dữ liệu khác |
| Phạm vi | Tập đã phục hồi có đủ bối cảnh cho câu hỏi không? |

Khả năng dùng view trong monitor, dashboard hoặc API cần được xác nhận riêng. Việc query được trong một giao diện không tự bảo đảm mọi đối tượng khác đều đọc nó theo cùng cách.

## 11. Đọc kết quả trong giới hạn của tập đã phục hồi

### 11.1. Count không tự là tổng traffic lịch sử

Nếu chỉ phục hồi error logs của checkout, count đó không có mẫu số của mọi request. Một request có thể có nhiều log và một số logs có thể chưa từng vào archive.

Không dùng tập phục hồi có chọn lọc để tính tỷ lệ lỗi toàn hệ thống mà chưa có quần thể phù hợp.

### 11.2. Sampling hoặc exclusion cũ vẫn là giới hạn

Rehydration không khôi phục những bản ghi đã bị loại trước khi ghi archive. Lựa chọn dữ liệu tại thời kỳ đó là một phần của kết luận.

### 11.3. Thông tin đã che không tự trở lại

Nếu archive giữ placeholder thay token hoặc nội dung đã được rút gọn, dữ liệu phục hồi phản ánh phiên bản đó. Không suy rằng archive luôn là bản raw trước mọi xử lý.

### 11.4. Tín hiệu khác có retention khác

Metrics, traces và logs có thể không còn cùng độ chi tiết ở thời kỳ cũ. Một trace ID trong log không bảo đảm trace vẫn được giữ.

Ghi rõ bằng chứng hiện có và khoảng trống. Không biến liên kết không mở được thành kết luận sự kiện chưa xảy ra.

## 12. Ví dụ điều tra một deployment cũ

Giả sử nhóm phát hiện checkout có bất thường quanh một deployment đã qua khoảng tìm kiếm thường xuyên.

### Chuẩn bị

Xác định mốc deploy, service/env, archive có hiệu lực và query lịch sử. Chọn một khoảng gồm trước/sau deploy đủ cho giả thuyết.

### Phục hồi

Khởi tạo công việc có tên/chủ sở hữu rõ, theo dõi quyền, phạm vi đọc và trạng thái. Nếu chỉ lấy lỗi, ghi ngay rằng tập đó không đủ để đo tổng traffic hoặc tỷ lệ hoàn tất.

### Phân tích

Trong historical view, xem log đại diện về timeout và retry. Group theo version hoặc dependency khi những field đó có trong dữ liệu cũ.

Đối chiếu với metrics/sự kiện còn khả dụng. Một thay đổi message có thể phản ánh logging khác, không tự chứng minh lỗi mới.

### Kết luận

Ghi quan sát cùng phạm vi: “Trong tập logs đã archive và phục hồi của service/môi trường này, thông điệp timeout xuất hiện quanh mốc deploy; dữ liệu trace thời kỳ đó không còn khả dụng, nên cơ chế bên trong chưa được xác nhận đầy đủ.”

Một kết luận có giới hạn rõ có giá trị hơn một nhận định chắc chắn vượt dữ liệu.

## 13. Kiểm thử đường archive–rehydrate bằng dữ liệu lab

Có thể tạo một fixture mới trong môi trường được phép, xác nhận nó đã archive rồi thử phục hồi một phạm vi nhỏ theo khả năng sản phẩm. Không cần đợi nhiều tuần để kiểm tra cơ chế cơ bản.

Fixture khái niệm:

```json
{
  "service": "learning-checkout-api",
  "env": "lab",
  "event_name": "rehydration_probe",
  "sequence": 1,
  "message": "Synthetic archive and restore test"
}
```

Quy trình:

1. Nguồn tạo timestamp hợp lệ và bản ghi mới.
2. Xác nhận bản ghi đi vào archive bằng bằng chứng phù hợp.
3. Chọn archive, thời gian và query của fixture.
4. Khởi tạo view/công việc nhỏ trong phạm vi được phép.
5. Theo dõi đến trạng thái có thể query.
6. Tìm fixture trong đúng view và event time.
7. So những trường quan trọng với dữ liệu đã archive.
8. Ghi vòng đời cùng cách kết thúc view theo chính sách.

Nếu bản ghi còn ở dataset thường xuyên, chỉ query historical view khi đối chiếu để không đếm lẫn bản sao ở hai phạm vi.

## 14. Sử dụng và chi phí của phục hồi

Một quy trình có thể liên quan đến lượng dữ liệu đọc/quét, dữ liệu đưa vào view, thời gian giữ và hoạt động lưu trữ/cloud. Cách ghi nhận cụ thể phụ thuộc tài khoản và dịch vụ.

Những cách kiểm soát có mục đích:

- Bắt đầu từ khoảng/câu hỏi rõ.
- Chọn đúng archive, tránh phạm vi chồng ngoài ý định.
- Dùng query có đủ bối cảnh nhưng không rộng vô ích.
- Xem ước lượng/trạng thái/sử dụng khi được cung cấp.
- Giữ view trong thời gian cần cho công việc theo khả năng hỗ trợ.
- Không tạo lại cùng công việc nhiều lần để chữa lỗi chưa phân loại.

Ít logs khớp cuối cùng không tự bảo đảm ít dữ liệu đã được quét. Cần đọc đơn vị và phạm vi thực của công cụ.

## 15. Vòng đời historical view và archive

Hoàn thành điều tra cần ghi kết quả, query và giới hạn trước khi view kết thúc khả dụng. Dữ liệu trong view có vòng đời riêng với object archive.

Kết thúc một view không nên được hiểu là đã xóa mọi object nguồn; xóa/lifecycle archive cũng không tự có cùng nghĩa với đóng một tập query. Mỗi thao tác cần được đọc theo phạm vi thực tế của hệ thống.

Nếu sau này cần phục hồi lại, vẫn phải có archive, quyền và khả năng xử lý phù hợp. Một báo cáo chỉ ghi “đã rehydrate được lần trước” chưa thay cho quản lý những điều kiện này.

## 16. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chọn archive hiện tại cho giai đoạn trước chuyển đổi | Không có tập cần tìm | Ghi khoảng hiệu lực và nguồn lịch sử |
| Dùng tên service/schema hôm nay cho log cũ | Query không khớp | Kiểm tra thay đổi metadata và ví dụ lịch sử |
| Tạo yêu cầu được coi là đã sẵn sàng | Query rỗng hoặc thiếu | Theo dõi trạng thái và phạm vi hoàn tất |
| Tìm theo giờ phục hồi | Không thấy event time cũ | Chọn đúng cửa sổ lịch sử |
| Phục hồi toàn bộ rồi mới đặt câu hỏi | Công việc lớn không cần thiết | Chọn phạm vi theo quyết định cần hỗ trợ |
| Tập error-only được dùng tính tỷ lệ toàn traffic | Mẫu số sai | Ghi quần thể và nguồn bổ sung |
| Tin archive luôn đầy đủ/raw | Kết luận vượt dữ liệu | Xem filter, pipeline và vòng đời archive |
| Chạy nhiều job trùng khi có lỗi | Tăng công việc và bản sao | Phân loại lỗi, theo dõi một phạm vi rõ |
| Chưa thử quyền đọc lại | Lưu được nhưng không điều tra được | Kiểm thử đường ghi–đọc bằng fixture nhỏ |

## 17. Bài thực hành rehydrate có phạm vi

Trong môi trường được phép hoặc bằng thiết kế khi chưa có quyền thực thi:

1. Viết câu hỏi lịch sử và tiêu chí đủ dữ liệu.
2. Xác định archive, phạm vi nguồn và thời gian hiệu lực.
3. Kiểm tra dữ liệu còn, quyền đọc/giải mã và khả năng sản phẩm.
4. Chọn khoảng cùng query, nêu điều gì cố ý nằm ngoài.
5. Mô tả hoặc khởi tạo công việc/view có tên và chủ sở hữu.
6. Theo dõi trạng thái, lỗi cùng phần đã hoàn thành.
7. Query đúng view, event time và schema lịch sử.
8. Đối chiếu một bản ghi cùng giới hạn của tập phục hồi.
9. Ghi cách quản lý sử dụng và vòng đời view.
10. Viết kết luận có bằng chứng, không coi tập đã chọn là mọi logs từng tồn tại.

Bài học hoàn tất khi người học đưa được một tập archive có mục đích vào khả năng phân tích và giải thích nó bao phủ những gì. Rehydration cùng historical view giúp mở lại bằng chứng lịch sử trong Datadog khi đường archive được chuẩn bị, nhưng độ tin cậy vẫn phụ thuộc phạm vi, quyền, schema và tính đầy đủ của dữ liệu đã lưu.