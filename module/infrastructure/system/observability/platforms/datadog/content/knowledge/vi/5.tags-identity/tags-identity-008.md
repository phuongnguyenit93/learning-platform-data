# Tránh xung đột tag, thiếu tag và giá trị không nhất quán

Tag giúp chọn đúng dữ liệu để điều tra và cảnh báo. Khi tag sai, biểu đồ vẫn có thể trông hợp lý nhưng đang mô tả một phạm vi khác với điều bạn nghĩ. Một monitor production có thể bỏ sót một phần workload, hoặc cùng dữ liệu có thể bị tìm thấy dưới hai môi trường mâu thuẫn.

Bài học này phân biệt ba nhóm lỗi: thiếu tag, giá trị không nhất quán và xung đột tag. Từ đó, bạn xây dựng cách xác định nguồn gán tag, sửa đúng phạm vi và kiểm chứng trên dữ liệu mới của metrics, logs và traces.

## 1. Ba nhóm lỗi cần tách biệt

| Nhóm lỗi | Ví dụ | Tác động |
|---|---|---|
| Thiếu tag | Log ứng dụng không có env | Không xuất hiện trong truy vấn có lọc môi trường |
| Không nhất quán | Cùng môi trường được gọi là prod và production | Dữ liệu bị chia thành nhiều nhóm ngoài dự định |
| Xung đột | Một nguồn có cả env:production và env:staging | Phạm vi dữ liệu trở nên mơ hồ |

Một trường hợp có thể chứa nhiều lỗi. Ví dụ, phiên bản mới có service khác tên cũ và còn thiếu version.

Không nên gọi mọi lỗi là “chưa có tag” rồi thêm lại cùng một tag ở tất cả các lớp. Cách đó có thể biến thiếu dữ liệu thành xung đột.

## 2. Xác định tag nào bắt buộc cho loại dữ liệu nào

Một hợp đồng tag cần mô tả phạm vi áp dụng.

| Loại dữ liệu | Ngữ cảnh cần xem xét |
|---|---|
| Traces của ứng dụng | env, service, version theo cấu hình instrumentation |
| Logs ứng dụng | Danh tính dịch vụ và môi trường; version khi phục vụ đối chiếu triển khai |
| Metrics workload | Những tag mà tuyến thu được thiết kế để cung cấp |
| Metrics host | Host, môi trường hoặc sở hữu theo kiến trúc host |
| Metrics integration | Danh tính tài nguyên hoặc instance phù hợp |
| Sự kiện triển khai | Dịch vụ, môi trường và phiên bản được triển khai |

Không mặc định mọi system metric phải có version của ứng dụng. Một host có thể chạy nhiều dịch vụ và tồn tại qua nhiều bản phát hành.

Unified Service Tagging dùng env, service và version để liên kết dữ liệu ứng dụng, nhưng cấu hình phải phù hợp nền tảng và loại nguồn. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/)

### 2.1. Thiếu dữ liệu và thiếu tag là hai việc khác nhau

Nếu không có log nào đến, bạn chưa có tập log để kết luận chúng thiếu env.

Cần tách:

- Nguồn không phát hoặc dữ liệu không đến.
- Dữ liệu đến nhưng không có tag.
- Dữ liệu có tag nhưng giá trị sai.
- Dữ liệu đúng nhưng truy vấn hoặc quyền xem không phù hợp.

Trước khi đo chất lượng tag, cần xác định tập dữ liệu thực sự được quan sát.

## 3. Tạo quy ước rõ về key và value

Một bảng quy ước đề xuất:

| Key | Ý nghĩa | Quy tắc ví dụ | Nguồn sự thật |
|---|---|---|---|
| env | Môi trường ứng dụng | production, staging, development | Đích triển khai |
| service | Dịch vụ vận hành | Tên ổn định theo ranh giới dịch vụ | Cấu hình dịch vụ |
| version | Bản ứng dụng | Liên hệ được với artifact | Pipeline phát hành |
| team | Chủ sở hữu | Mã nhóm đã thống nhất | Danh mục sở hữu |
| region | Vùng triển khai | Giá trị theo nguồn được chọn | Metadata nền tảng |

Đây là mẫu thiết kế, không phải danh sách đầy đủ bắt buộc của Datadog.

Với mỗi key, xác định:

1. Áp dụng cho đối tượng nào?
2. Có bắt buộc không?
3. Một hay nhiều giá trị là hợp lệ?
4. Giá trị đến từ đâu?
5. Ai được thay quy ước?
6. Kiểm chứng bằng dữ liệu nào?

### 3.1. Key chỉ nên mang một ý nghĩa

Không dùng team ở một nơi để chỉ nhóm sở hữu, còn nơi khác để chỉ nhóm khách hàng. Hai thông tin cần hai key phù hợp về ngữ nghĩa.

Tương tự, không dùng env để chứa một chuỗi tự do pha trộn môi trường, vùng và phiên bản mà không có quy tắc.

### 3.2. Một quy ước tên đơn giản

Có thể chọn chữ thường, tên rõ nghĩa và dấu phân cách nhất quán. Ví dụ:

```text
env:production
service:learning-api
team:learning-platform
```

Tránh tạo nhiều biến thể như learning_api, learning-api và learningapi cho cùng một dịch vụ nếu không có lý do phân biệt.

Datadog có quy tắc chuẩn hóa tag, trong khi log attributes và span attributes không được chuẩn hóa giống metric tags. Đừng dựa vào một phép đổi chữ hoa hay ký tự để giả định mọi loại dữ liệu sẽ tự khớp. [Getting Started with Tags](https://docs.datadoghq.com/getting_started/tagging/)

## 4. Lỗi thiếu tag

### 4.1. Biểu hiện

Ví dụ:

- Bỏ điều kiện env thì có dữ liệu, thêm env:production thì hết.
- Một phần logs có service, phần khác chỉ có message.
- Traces mới có version nhưng metrics workload chưa có.
- Host có tag team nhưng log gửi qua một tuyến khác không mang cùng ngữ cảnh.

### 4.2. Những nguyên nhân cần xem xét

| Lớp | Khả năng |
|---|---|
| Ứng dụng | Biến hoặc cấu hình không đến đúng tiến trình |
| SDK | Chưa đọc cấu hình, sai thời điểm khởi tạo hoặc không hỗ trợ cơ chế đang dùng |
| Workload | Label hoặc metadata chưa được đặt đúng đối tượng |
| Agent | Không đọc đúng cấu hình hoặc không nhận diện nguồn |
| Integration | Tag không được gắn ở instance cần thiết |
| Tuyến log | Ngữ cảnh không được đưa vào hoặc bị thay đổi trong xử lý |
| Triển khai | Chỉ một phần replica nhận cấu hình mới |

Các nguồn tag có thể gồm cấu hình Agent, từng integration, giao diện, API hoặc thư viện gửi dữ liệu. Cần xác định nguồn thực sự được dùng thay vì suy ra từ một tệp mẫu. [Assigning Tags](https://docs.datadoghq.com/getting_started/tagging/assigning_tags/)

### 4.3. Cách điều tra

1. Tìm một mẫu dữ liệu chắc chắn thuộc nguồn bị ảnh hưởng.
2. Mở chi tiết mẫu, xem tag hoặc thuộc tính thực tế.
3. Xác nhận hợp đồng có yêu cầu tag đó cho mẫu này không.
4. Đối chiếu cấu hình nguồn và tiến trình đang chạy.
5. Theo dõi ngữ cảnh qua từng chặng.
6. Sửa tại nơi chịu trách nhiệm gán.
7. Phát dữ liệu mới và kiểm chứng.

Không thêm version của ứng dụng vào cấu hình host chỉ vì một metric host không có version. Trước hết phải kiểm tra phạm vi áp dụng.

## 5. Giá trị không nhất quán

Giả sử staging dùng các giá trị:

```text
env:staging
env:stage
env:preprod
```

Có thể đó là ba môi trường khác nhau, hoặc cùng một môi trường bị đặt tên ba cách. Cần xác minh ý nghĩa, không tự gộp chỉ vì nghe tương tự.

### 5.1. Thống kê giá trị trước khi đổi

Ghi:

| Giá trị quan sát | Nguồn | Ý nghĩa thực | Giá trị chuẩn dự kiến |
|---|---|---|---|
| prod | SDK của API | Production | production |
| production | Logs của API | Production | production |
| preprod | Workload kiểm thử trước phát hành | Cần xác minh | Chưa kết luận |

Một quy tắc chuẩn hóa tốt phải giữ được những khác biệt có ý nghĩa.

### 5.2. Phân biệt lỗi chính tả và đổi tên có chủ đích

Đổi tên service là thay đổi danh tính vận hành. Nó có thể ảnh hưởng dashboard, monitor, tài liệu và công cụ tự động.

Đừng sửa một giá trị trong pipeline mà không xem các nguồn khác còn dùng tên cũ. Cần xác định thời điểm chuyển tiếp và các truy vấn liên quan.

### 5.3. Không coi chuẩn hóa là sửa mọi nguồn

Ví dụ, pipeline đổi một giá trị log có thể giúp logs nhất quán, nhưng SDK vẫn phát traces với tên cũ. Khi đó chỉ một tuyến được sửa.

Cần duy trì quy ước tại nguồn sự thật rồi áp dụng vào từng tuyến, thay vì liên tục thêm những phép sửa độc lập ở hạ nguồn.

## 6. Xung đột tag

### 6.1. Không phải key nhiều giá trị nào cũng sai

Một tài nguyên có thể có nhiều thuộc tính hợp lệ cùng một key theo thiết kế. Điều cần xác định là ý nghĩa có cho phép nhiều giá trị hay không.

Ví dụ, một key mô tả những khả năng của một thành phần có thể có nhiều giá trị. Nhưng nếu hợp đồng xác định env là một môi trường duy nhất cho một workload, hai giá trị production và staging là xung đột.

Không dùng một bộ kiểm tra “mọi key chỉ được một value” cho toàn bộ dữ liệu nếu chưa xem ngữ nghĩa.

### 6.2. Xung đột thường đến từ gắn tag nhiều lớp

```mermaid
flowchart TB
    A[Tag toàn cục ở host] --> D[Dữ liệu cuối cùng]
    B[Metadata workload] --> D
    C[SDK hoặc tuyến log] --> D
    D --> Q[Truy vấn và cảnh báo]
```

Giả sử host gắn env:production nhưng một workload trên host thực sự là staging. Thêm env:staging tại workload chưa chắc tự xóa giá trị toàn cục.

Tài liệu Unified Service Tagging nêu tình huống tag env toàn cục và tag khác ở pod có thể cùng xuất hiện; với custom StatsD metrics, tags cũng có hành vi bổ sung thay vì một quy tắc ghi đè chung. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/)

Vì vậy, không áp dụng giả định “giá trị cuối cùng luôn thắng” cho mọi loại telemetry.

### 6.3. Cách sửa xung đột

1. Xác định đối tượng mà tag đang mô tả.
2. Xác định giá trị đúng từ nguồn sự thật.
3. Liệt kê tất cả nơi có thể gán cùng key.
4. Loại bỏ nguồn gán không đúng phạm vi hoặc sửa cách ánh xạ.
5. Kiểm chứng từng tuyến bằng dữ liệu mới.
6. Kiểm tra những bộ lọc trước đây có thể đã nhận dữ liệu sai.

Không chỉ thêm một giá trị thứ ba để mô tả “đúng nhất”.

## 7. Lập bản đồ nguồn gán tag

Một bảng như sau giúp tìm chỗ xung đột:

| Key | Ứng dụng hoặc SDK | Workload | Agent hoặc integration | Tuyến xử lý | Nguồn chủ trì |
|---|---|---|---|---|---|
| env | Có thể nhận biến triển khai | Label theo môi trường | Chỉ gắn toàn cục khi đúng phạm vi | Ánh xạ nếu cần | Cấu hình triển khai |
| service | Cấu hình dịch vụ | Metadata tương ứng | Theo nguồn hoặc instance | Có thể remap | Danh tính dịch vụ |
| version | Từ artifact | Label phát hành | Không tự ép ở host dùng chung | Giữ hoặc ánh xạ | Pipeline phát hành |
| team | Có thể nhận từ cấu hình | Metadata sở hữu | Theo phạm vi tài nguyên | Ánh xạ theo chính sách | Danh mục sở hữu |

Bảng mô tả trách nhiệm mong muốn, không phải thứ tự ưu tiên kỹ thuật của Datadog.

Một nơi có thể cấp cùng giá trị cho nhiều cơ chế. Điều đó khác với việc mỗi cơ chế tự quyết định một giá trị riêng.

### Ví dụ tốt

Pipeline xác định:

```text
env = staging
service = learning-api
version = 2026.11.29.1
```

Từ ba giá trị đó, cấu hình SDK, labels và tuyến log được sinh theo nền tảng.

### Ví dụ dễ lỗi

- Người phát triển đặt env trong mã.
- Nhóm nền tảng đặt env khác trên host.
- Một pipeline log đổi tên theo quy tắc cũ.
- Một dashboard thêm điều kiện OR để bù.

Dữ liệu có thể nhìn đầy đủ trong một dashboard nhưng hợp đồng danh tính vẫn không rõ ràng.

## 8. Tìm dữ liệu thiếu hoặc dùng biến thể trong logs

Các truy vấn sau dành cho Logs Explorer, trong phạm vi bạn được phép xem.

Tìm logs của dịch vụ không có tag env:

```text
service:learning-api -env:*
```

Tìm hai giá trị đang dùng cho cùng môi trường để phục vụ đối chiếu:

```text
service:learning-api (env:prod OR env:production)
```

Tìm một đợt thử cụ thể:

```text
service:learning-api @lab_run:tag-validation-001
```

Logs có cú pháp riêng cho tag, reserved attributes và thuộc tính tùy chỉnh; không bắt buộc tạo facet trước khi tìm theo thuộc tính. [Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/)

### 8.1. Dùng truy vấn rộng như một công cụ chẩn đoán

Nếu truy vấn production không có kết quả nhưng truy vấn theo service có, hãy mở mẫu dữ liệu và xem ngữ cảnh. Đó có thể là thiếu env hoặc giá trị khác, cũng có thể là dữ liệu từ môi trường khác thực sự.

Không suy ra “mọi log tìm được đều là production” chỉ vì bạn đang điều tra production.

### 8.2. Không sao chép cú pháp giữa mọi explorer

Metrics, traces, logs và các trang tài nguyên có cơ chế truy vấn khác nhau. Cùng ý nghĩa kiểm chứng cần được thể hiện bằng công cụ của đúng loại dữ liệu.

Một truy vấn tìm logs thiếu env không chứng minh metrics hay traces không thiếu tag.

## 9. Kiểm chứng trên nhiều loại tín hiệu

Chọn một workload và một đợt phát dữ liệu mới.

| Mẫu kiểm chứng | Điều cần đối chiếu |
|---|---|
| Một trace của ứng dụng | env, service, version của phạm vi ứng dụng |
| Một log liên quan | Giá trị cuối sau xử lý và thông tin tương quan nếu có |
| Một chuỗi metric workload phù hợp | Những tag được thiết kế cho metric |
| Một host | Tag cấp host và ranh giới với workload |
| Cấu hình đang chạy | Giá trị thực tế, không chỉ template nguồn |

### 9.1. Dùng dữ liệu mới sau khi sửa

Dữ liệu lịch sử có thể vẫn chứa giá trị cũ. Đổi cấu hình nguồn không mặc định viết lại mọi dữ liệu trước đó.

Ghi mốc triển khai và chỉ ra tập dữ liệu nào được dùng để xác nhận bản sửa.

### 9.2. Kiểm tra nhiều replica

Một pod đúng không chứng minh cả deployment đúng. Có thể vẫn còn replica cũ, một nhánh triển khai khác hoặc worker khởi tạo theo cách khác.

Chọn mẫu theo những nhóm cấu hình có khả năng khác nhau: phiên bản, môi trường, kiểu workload hoặc tuyến phát dữ liệu.

### 9.3. Kiểm tra trường hợp tiêu cực

Ngoài việc tìm được dữ liệu dưới giá trị đúng, hãy kiểm tra dữ liệu mới có còn xuất hiện dưới giá trị sai không.

Ví dụ, sau sửa env của workload staging, cần xác nhận dữ liệu mới của chính workload đó không còn được phân loại là production ngoài dự định.

Không xóa dữ liệu lịch sử chỉ để phép kiểm tra không còn thấy tên cũ; cần giới hạn thời gian đúng.

## 10. Đo chất lượng tag với mẫu số rõ ràng

Một chỉ số có thể dùng cho tập log quan sát:

```text
Độ đầy đủ của env =
số sự kiện thuộc phạm vi áp dụng có env hợp lệ
/
tổng số sự kiện quan sát thuộc phạm vi áp dụng
```

Nếu 95 trong 100 sự kiện quan sát có env hợp lệ, tỷ lệ của tập mẫu là 95%.

Điều đó không có nghĩa:

- 95% host đã có tag.
- 95% dịch vụ đã được bao phủ.
- 95% dữ liệu đáng lẽ phát đã đến.
- Toàn bộ logs đều đúng về service và version.

Mẫu số quyết định ý nghĩa.

Có thể theo dõi riêng:

| Chỉ số | Đơn vị đánh giá |
|---|---|
| Đầy đủ | Sự kiện, chuỗi dữ liệu hoặc tài nguyên theo phạm vi |
| Hợp lệ | Giá trị nằm trong quy ước |
| Nhất quán | Cùng đối tượng có cùng ngữ nghĩa qua các tuyến |
| Xung đột | Đối tượng mang những giá trị loại trừ nhau |
| Độ bao phủ nguồn | Nguồn được quan sát so với danh sách mong đợi |

Một dịch vụ phát lượng log lớn có thể chi phối tỷ lệ tính theo số sự kiện. Nếu mục tiêu là quản trị fleet, cần thêm cách đánh giá theo workload hoặc tài nguyên.

## 11. Phòng ngừa bằng quy trình triển khai

### 11.1. Kiểm tra cấu hình trước khi triển khai

Có thể đặt các kiểm tra tại nguồn quản lý:

- Key bắt buộc có trong cấu hình phù hợp.
- env nằm trong tập cho phép.
- service có tên đúng quy ước.
- version được lấy từ artifact.
- Các biểu diễn SDK và metadata dùng cùng giá trị.
- Không có bí mật hoặc định danh từng request trong tag metrics.
- Không có env toàn cục sai với phạm vi host hoặc cluster.

Kiểm tra tĩnh phát hiện được một số lỗi nhập liệu, nhưng chưa chứng minh tiến trình nhận cấu hình và dữ liệu cuối đúng.

### 11.2. Kiểm tra sau triển khai

Phát một hoạt động tổng hợp được phép, tìm dữ liệu mới và điền ma trận kiểm chứng. Nếu chưa đạt, ghi rõ loại tín hiệu hoặc replica nào khác dự kiến.

Đây là bước nối cấu hình với hành vi thực tế.

### 11.3. Duy trì một người chịu trách nhiệm cho quy ước

Quy ước cần nơi quản lý và người cập nhật khi có dịch vụ hoặc môi trường mới. Nếu nhiều nhóm tự thêm các tên “tương đương”, sai lệch sẽ quay lại.

Việc kiểm tra chất lượng có thể là một phần bàn giao dịch vụ và đánh giá thay đổi, thay vì chỉ thực hiện khi có sự cố.

## 12. Sửa dữ liệu cũ và chuyển tiếp truy vấn

Một bản sửa tại nguồn thường cần giai đoạn chuyển tiếp:

1. Ghi giá trị cũ và giá trị chuẩn.
2. Xác định thời điểm dữ liệu mới bắt đầu dùng chuẩn.
3. Cập nhật dashboard và monitor liên quan.
4. Nếu cần truy vấn cả lịch sử, dùng phạm vi hỗ trợ có chủ đích.
5. Ghi thời điểm kết thúc cấu hình chuyển tiếp.
6. Kiểm tra không còn nguồn mới phát sai.

Ví dụ, một truy vấn OR cho prod và production có thể phục vụ điều tra lịch sử. Nhưng nếu giữ mãi mà không đo nguồn mới, nó có thể che việc chuẩn hóa chưa hoàn tất.

Cơ chế alias hoặc remap của một loại dữ liệu không tự là thao tác sửa mọi tag trong mọi sản phẩm. Cần xem đúng chức năng và giới hạn khi quyết định.

## 13. Hệ quả đối với cảnh báo và chi phí dữ liệu

### 13.1. Cảnh báo có thể bỏ sót hoặc gộp sai

Một monitor lọc env:production không nhìn thấy những sự kiện production bị thiếu tag. Một monitor không lọc môi trường có thể gộp lỗi thử nghiệm vào lỗi thật.

Với tỷ lệ lỗi, cả tử số và mẫu số phải cùng phạm vi phù hợp. Nếu một phần dữ liệu có tag khác, tỷ lệ có thể sai ngay cả khi từng truy vấn vẫn trả số.

### 13.2. Tag dư không phải cách bù cho thiếu thiết kế

Đưa mọi thuộc tính vào tag làm việc quản trị khó hơn, đặc biệt khi giá trị thay đổi không giới hạn.

Tag không nên lấy từ những nguồn như timestamp từng sự kiện, user ID hoặc request ID cho mục tiêu metrics tổng hợp. [Getting Started with Tags](https://docs.datadoghq.com/getting_started/tagging/)

Thông tin chi tiết có thể phù hợp hơn với thuộc tính log hoặc trace theo chính sách dữ liệu. Điều này vẫn cần kiểm soát quyền và khối lượng; không có loại telemetry nào được bỏ qua thiết kế chỉ vì không gọi là tag metrics.

### 13.3. Sửa bộ lọc không thay đổi lượng dữ liệu đã thu

Loại một môi trường khỏi dashboard không tự ngăn nguồn phát hoặc giảm lượng dữ liệu đã gửi. Nếu cần điều chỉnh thu thập, phải thay đúng lớp nguồn hoặc tuyến xử lý được giao.

## 14. Bài tập phân loại và khắc phục

### Bối cảnh

Một learning-api có ba replica. Traces dùng env:prod, logs dùng env:production, một replica thiếu version, còn host mang env:staging.

### Yêu cầu 1: Phân loại

Chỉ ra lỗi nào là không nhất quán, thiếu tag và xung đột tiềm tàng. Giải thích những điều chưa thể kết luận nếu chưa xem dữ liệu thực.

### Yêu cầu 2: Lập bản đồ nguồn

Ghi nơi env, service và version được gán tại SDK, metadata, Agent và tuyến log. Chọn nguồn sự thật cho từng giá trị.

### Yêu cầu 3: Thiết kế bản sửa

Mô tả thay đổi theo đúng phạm vi. Không thêm env chuẩn ở mọi nơi mà chưa gỡ nguyên nhân mâu thuẫn.

### Yêu cầu 4: Kiểm chứng

Phát dữ liệu thử mới, kiểm tra từng replica và từng loại tín hiệu phù hợp. Ghi cả việc giá trị đúng xuất hiện và giá trị sai còn tồn tại hay không.

### Yêu cầu 5: Kiểm tra tài nguyên vận hành

Xem dashboard và monitor dùng giá trị cũ. Ghi kế hoạch chuyển tiếp cho lịch sử và tiêu chí kết thúc.

## 15. Tự kiểm tra kiến thức

1. Thiếu tag, không nhất quán và xung đột khác nhau như thế nào?
2. Vì sao phải xác định phạm vi áp dụng trước khi yêu cầu một tag?
3. Tại sao một metric host không có version chưa chắc là lỗi?
4. Có thể mặc định giá trị được gán sau luôn ghi đè giá trị trước không?
5. Khi nào một key nhiều giá trị là hợp lệ?
6. Cần kiểm tra những nguồn nào nếu env trong logs khác traces?
7. Vì sao thêm điều kiện OR có thể che việc sửa chưa hoàn tất?
8. Tỷ lệ đầy đủ tính theo số log khác tỷ lệ tính theo số workload ra sao?
9. Kiểm tra cấu hình tĩnh còn thiếu bằng chứng gì?
10. Sau khi sửa, vì sao phải xem cả dữ liệu đúng và dữ liệu còn sai?

Tag đáng tin cậy là kết quả của một hợp đồng rõ, nguồn gán có trách nhiệm và kiểm chứng trên dữ liệu mới. Khi ba yếu tố đó được duy trì, truy vấn và cảnh báo có thể phản ánh đúng phạm vi hệ thống mà bạn muốn vận hành.