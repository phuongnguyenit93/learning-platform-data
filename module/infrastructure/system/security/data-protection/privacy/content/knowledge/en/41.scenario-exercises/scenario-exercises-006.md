# Đưa dữ liệu production vào kiểm thử

Một lỗi chỉ xuất hiện khi hệ thống xử lý dữ liệu có cấu trúc thật: tên tiếng Việt có dấu, địa chỉ dài, hồ sơ nhiều quan hệ, dữ liệu lịch sử hoặc các trường hợp hiếm trong nghiệp vụ. Vì vậy, đội phát triển đôi khi đề nghị sao chép dữ liệu production sang môi trường test để tái hiện lỗi. Cách làm này có thể giúp tìm nguyên nhân, nhưng cũng tạo thêm bản sao dữ liệu cá nhân, mở rộng số người có thể truy cập và làm thay đổi nơi dữ liệu được lưu, chia sẻ, sao lưu hoặc xóa.

Bài học **“Đưa dữ liệu production vào kiểm thử”** thuộc chương **Thực hành theo tình huống** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Nội dung đặt quyết định sử dụng dữ liệu production trong bối cảnh bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu: xác định mục đích, giảm thu thập, minh bạch, thực hiện quyền của chủ thể, quản lý chia sẻ, lưu giữ/xóa và đánh giá tác động quyền riêng tư. Trọng tâm là chọn dữ liệu và môi trường phù hợp, kiểm soát ngoại lệ có căn cứ, bảo vệ dữ liệu trong suốt quá trình và xác minh việc dọn dẹp sau kiểm thử.

Sau bài học, người học có thể:

- Giải thích vì sao dữ liệu production không tự động được phép dùng trong phát triển, kiểm thử, demo hoặc đào tạo.
- Chọn thứ tự ưu tiên giữa dữ liệu tổng hợp (synthetic), fixture giả lập, dữ liệu đã biến đổi và dữ liệu production được kiểm soát đặc biệt.
- Đánh giá mục đích, tính cần thiết, phạm vi, dữ liệu nhạy cảm, bên nhận và rủi ro trước khi tạo bản sao.
- Thiết kế môi trường test với quyền truy cập, mạng, logging, backup, retention và giám sát phù hợp.
- Lập phương án giảm định danh/ẩn danh hóa, kiểm tra khả năng tái nhận dạng và giới hạn dữ liệu theo mục tiêu tái hiện lỗi.
- Thực hiện quy trình phê duyệt ngoại lệ, chuyển dữ liệu, kiểm thử, xử lý kết quả, xóa bản sao và lưu bằng chứng.

## 1. Tình huống mở đầu: lỗi chỉ tái hiện trên dữ liệu thật

Một hệ thống đặt lịch khám gặp lỗi khi người dùng có nhiều lần hẹn, thay đổi số điện thoại và tên có ký tự đặc biệt. Bộ dữ liệu synthetic hiện tại chỉ có một lịch hẹn cho mỗi người, tên ngắn và số điện thoại chuẩn hóa. Đội phát triển đề nghị sao chép toàn bộ database production sang staging để tái hiện lỗi.

Đề xuất này đặt ra nhiều câu hỏi:

- Có thật sự cần toàn bộ database, hay chỉ cần một nhóm bản ghi liên quan đến lỗi?
- Có thể tạo dữ liệu tổng hợp giữ nguyên cấu trúc, quan hệ và đặc điểm gây lỗi không?
- Nếu cần dữ liệu thật, những trường nào phải được giữ nguyên, trường nào có thể thay thế?
- Môi trường staging có cùng phân quyền, mã hóa, logging, backup và giám sát như production không?
- Nhà cung cấp dịch vụ test, công cụ APM, hệ thống ticket hoặc tài khoản nhà thầu có nhận dữ liệu không?
- Ai phê duyệt, thời hạn sử dụng và cách chứng minh đã xóa mọi bản sao là gì?

**Quyết định không bắt đầu bằng câu hỏi “có thể export database không?”** mà bằng câu hỏi “cần quan sát điều gì để xác định nguyên nhân lỗi?”. Mục tiêu càng cụ thể thì dữ liệu cần dùng càng có thể giảm.

### Rủi ro khi sao chép production

1. **Tạo thêm bản sao:** dữ liệu tồn tại ở staging, máy cá nhân, tệp export, snapshot, log và artifact kiểm thử.
2. **Mở rộng quyền truy cập:** developer, tester, nhà thầu hoặc tài khoản CI có thể xem dữ liệu ngoài phạm vi công việc ban đầu.
3. **Thay đổi mục đích:** dữ liệu được thu cho dịch vụ thật nhưng bị dùng để debug, demo hoặc kiểm thử tự do.
4. **Chia sẻ ra ngoài:** fixture, trace, ảnh chụp màn hình hoặc báo cáo lỗi có thể được tải lên công cụ bên thứ ba.
5. **Lưu giữ sai hạn:** bản sao test không được áp dụng lịch xóa của dữ liệu nguồn hoặc không có owner.
6. **Tái nhận dạng:** xóa tên nhưng giữ ngày sinh, mã khách hàng, địa chỉ hoặc ID liên kết vẫn có thể nhận ra cá nhân.
7. **Ảnh hưởng quyền của chủ thể:** yêu cầu xóa hoặc hạn chế xử lý có thể không lan tới các bản sao test.

## 2. Quy tắc quyết định: dữ liệu production là ngoại lệ

Một quy trình tốt cần ưu tiên các lựa chọn ít xâm phạm hơn:

| Lựa chọn | Đặc điểm | Khi nên cân nhắc |
| --- | --- | --- |
| **Synthetic data** | Dữ liệu được tạo nhân tạo, không lấy bản ghi cá nhân thật làm đầu vào trực tiếp | Lựa chọn đầu tiên cho kiểm thử chức năng, tải, tích hợp và phần lớn demo |
| **Fixture mô phỏng** | Tập dữ liệu nhỏ mô tả đúng trường hợp lỗi bằng giá trị giả | Khi cần tái hiện một edge case hoặc quan hệ dữ liệu cụ thể |
| **Dữ liệu production đã biến đổi** | Một số trường được thay, tổng hợp hoặc giảm độ chi tiết; vẫn phải đánh giá nguy cơ liên kết | Khi cấu trúc/phân phối thật cần thiết và biện pháp biến đổi đủ phù hợp |
| **Dữ liệu production được giới hạn** | Chỉ một tập con, trường và thời gian cần thiết, trong môi trường kiểm soát | Ngoại lệ khi phương án ít dữ liệu hơn không thể đáp ứng mục tiêu đã chứng minh |
| **Toàn bộ bản sao production** | Sao chép diện rộng cả dữ liệu và quan hệ | Rủi ro cao; chỉ xem xét trong trường hợp đặc biệt, có đánh giá và phê duyệt nghiêm ngặt |

**Dữ liệu giả không mặc nhiên an toàn nếu được tạo bằng cách sao chép bản ghi thật rồi chỉ đổi tên.** Nếu giá trị hiếm, quan hệ hoặc tổ hợp thuộc tính vẫn giữ nguyên, người có thông tin phụ có thể nhận diện chủ thể. Tương tự, mã hóa hoặc băm định danh không nhất thiết làm dữ liệu trở thành ẩn danh.

Một quyết định sử dụng production cần chứng minh tối thiểu:

- Mục tiêu kiểm thử cụ thể và lý do dữ liệu synthetic không đủ.
- Trường dữ liệu, số lượng chủ thể và thời gian cần sử dụng tối thiểu.
- Căn cứ xử lý, thông báo, điều kiện pháp lý/hợp đồng và trách nhiệm của các bên đã được xác minh.
- Môi trường, danh tính truy cập, biện pháp bảo vệ và nơi dữ liệu có thể đi tới.
- Owner, người phê duyệt, thời điểm hết hiệu lực, phương án xóa và bằng chứng kết thúc.

## 3. Phân biệt môi trường và mục đích sử dụng

Không phải môi trường nào ngoài production cũng giống nhau. Cần xác định **ai sử dụng, vì sao, dữ liệu nào và hệ thống nào nhận**.

| Môi trường | Mục đích điển hình | Dữ liệu nên dùng |
| --- | --- | --- |
| Local development | Phát triển logic và tái hiện lỗi đơn lẻ | Synthetic fixture, mock response |
| Unit/integration test | Kiểm thử hàm, hợp đồng API và tương tác thành phần | Dữ liệu tổng hợp, factory, mock service |
| CI pipeline | Kiểm thử tự động mỗi lần build | Fixture tổng hợp, dữ liệu giả ổn định và có thể tái tạo |
| QA/staging | Kiểm thử luồng gần production và nghiệm thu | Synthetic hoặc dữ liệu đã biến đổi/được phê duyệt theo nhu cầu |
| Performance/load test | Đo tải, dung lượng, phân phối và đặc tính truy vấn | Synthetic dataset với quy mô/phân phối phù hợp |
| UAT/demo/training | Người dùng nội bộ/khách hàng làm quen chức năng | Demo dataset hư cấu; không dùng hồ sơ thật để trình diễn |
| Forensic/incident investigation | Điều tra sự cố thật theo nhiệm vụ được cấp | Chỉ dữ liệu/chứng cứ cần thiết trong kho điều tra kiểm soát riêng |

**Tên môi trường “staging” không phải biện pháp bảo vệ.** Một staging có nhiều tài khoản admin, plugin debug, public URL và backup mở rộng có thể có rủi ro cao hơn production. Trước khi dùng bất kỳ dữ liệu cá nhân nào, phải đánh giá cấu hình thực tế và các luồng tích hợp.

### Tách mục đích

- Kiểm thử chức năng không tự cho phép dùng dữ liệu để demo.
- Debug một lỗi không tự cho phép đưa bản ghi vào kho analytics.
- Kiểm tra hiệu năng không tự cần giữ nội dung hồ sơ đầy đủ.
- Đào tạo nhân viên không cần mở lịch sử khách hàng thật nếu dữ liệu giả có thể mô tả tình huống.
- Điều tra sự cố có thể cần chứng cứ thật theo quy trình riêng, nhưng không nên chuyển thẳng toàn bộ chứng cứ sang môi trường phát triển.

## 4. Đánh giá tính cần thiết trước khi xin dữ liệu

Hãy diễn đạt mục tiêu kiểm thử thành câu hỏi có thể trả lời:

**Ví dụ mơ hồ:** “Cần database production để test tính ổn định.”

**Ví dụ cụ thể:** “Cần tái hiện lỗi sắp xếp lịch hẹn khi một tài khoản có 12 lịch, trong đó 3 lịch bị hủy, 2 lịch đổi giờ và một trường thời gian lưu theo múi giờ khác. Cần giữ số quan hệ và trạng thái; tên, email và số điện thoại không ảnh hưởng đến lỗi.”

Ví dụ cụ thể cho thấy có thể tạo fixture synthetic với cấu trúc tương đương, không cần chuyển thông tin liên hệ thật.

### Bảng phân tích tính cần thiết

| Câu hỏi | Bằng chứng mong đợi | Nếu không có |
| --- | --- | --- |
| Lỗi nào cần tái hiện? | Ticket, mã lỗi, bước tái hiện và kết quả mong đợi | Chưa đủ cơ sở xin dữ liệu production |
| Trường nào gây ra lỗi? | Phân tích code path, schema, query hoặc input boundary | Thử cô lập bằng synthetic trước |
| Đặc tính dữ liệu nào cần giữ? | Cardinality, quan hệ, độ dài, phân phối, encoding, null/duplicate | Không sao chép các trường không cần |
| Có thể tạo dữ liệu tương tự không? | Kết quả thử fixture hoặc generator | Ghi rõ giới hạn và thử phương án thay thế |
| Cần bao nhiêu bản ghi? | Số lượng tối thiểu tái hiện điều kiện lỗi | Không dùng cả bảng hoặc toàn bộ tenant |
| Cần giữ trong bao lâu? | Thời điểm chạy test và điều kiện đóng | Không tạo bản sao không có hạn kết thúc |
| Ai phải truy cập? | Danh sách vai trò và nhiệm vụ | Thu hẹp quyền hoặc dừng yêu cầu |

Nếu dữ liệu production thực sự cần thiết để hiểu một tình huống đặc biệt, phải mô tả **điều gì không thể tái tạo bằng dữ liệu giả** và tại sao. “Nhanh hơn” hoặc “tiện hơn” thường không đủ để biện minh cho việc sao chép dữ liệu cá nhân diện rộng.

## 5. Chọn phương pháp tạo dữ liệu kiểm thử

### 5.1. Synthetic data

Synthetic data được tạo từ quy tắc, generator, mô hình hoặc kịch bản do nhóm kiểm thử thiết kế. Một generator tốt có thể tạo ra:

- Quan hệ một-nhiều, nhiều-nhiều và khóa ngoại hợp lệ.
- Giá trị thiếu, trùng, biên, Unicode, ký tự đặc biệt và dữ liệu rất dài.
- Ngày giờ lệch múi giờ, trạng thái chuyển đổi và thứ tự sự kiện phức tạp.
- Phân phối kích thước hoặc tần suất gần với hệ thống để kiểm tra tải.
- Loại dữ liệu nhạy cảm giả lập nhằm kiểm tra masking, quyền truy cập và quy trình xóa.

Không dùng email hoặc số điện thoại ngẫu nhiên có khả năng thuộc về người thật. Có thể dùng miền dành cho ví dụ như example.invalid, tên miền không thể phân giải hoặc quy ước fixture nội bộ. Đối với số định danh, thẻ thanh toán và dữ liệu sức khỏe, nên dùng giá trị test rõ ràng thay vì một giá trị có vẻ hợp lệ và có thể trùng người thật.

### 5.2. Fixture theo trường hợp

Fixture mô phỏng một trường hợp lỗi có cấu trúc nhỏ, dễ review và tái chạy:

~~~json
{
  "case_id": "BOOKING-TIMEZONE-042",
  "account_ref": "synthetic-account-042",
  "appointments": [
    {
      "appointment_ref": "appt-demo-001",
      "state": "confirmed",
      "local_time": "2026-11-30T09:00:00+07:00",
      "source_timezone": "Asia/Ho_Chi_Minh"
    },
    {
      "appointment_ref": "appt-demo-002",
      "state": "cancelled",
      "local_time": "2026-11-29T18:30:00+07:00",
      "source_timezone": "Asia/Ho_Chi_Minh"
    },
    {
      "appointment_ref": "appt-demo-003",
      "state": "rescheduled",
      "local_time": "2026-11-30T02:00:00Z",
      "source_timezone": "UTC"
    }
  ],
  "contact_email": "fixture-042@example.invalid",
  "private_note": "SYNTHETIC_NOTE_ONLY"
}
~~~

Các giá trị trên là dữ liệu giả lập. Dữ liệu fixture nên có version, owner và mục đích; không cần gắn thêm tên/email thật chỉ để làm ví dụ có vẻ tự nhiên.

### 5.3. Dữ liệu đã biến đổi

Nếu cần giữ đặc tính từ production, có thể dùng một hoặc nhiều biện pháp:

- **Thay thế (substitution):** thay tên, email, số điện thoại và ID bằng giá trị tổng hợp.
- **Tổng quát hóa (generalization):** chuyển ngày sinh thành nhóm tuổi, GPS thành khu vực rộng hơn khi vẫn đủ mục tiêu.
- **Làm nhiễu (perturbation):** điều chỉnh số liệu theo cách được đánh giá phù hợp với mục tiêu thống kê.
- **Hoán vị (shuffling):** tráo giá trị giữa bản ghi; phải kiểm tra tổ hợp thuộc tính và quan hệ vẫn có thể nhận diện.
- **Lấy mẫu có giới hạn:** chỉ chọn bản ghi và trường tối thiểu; lấy mẫu không tự xóa khả năng nhận diện.
- **Tổng hợp (aggregation):** cung cấp số lượng/tỷ lệ thay vì dữ liệu cấp cá nhân.
- **Tạo lại quan hệ:** thay ID và khóa liên kết bằng ID tổng hợp, giữ cấu trúc quan hệ cần kiểm thử.

Không có một phép biến đổi nào phù hợp mọi dữ liệu. Nếu còn giữ khóa ánh xạ, dữ liệu vẫn là giả danh và có thể liên kết lại. Nếu tổ hợp thuộc tính hiếm vẫn không đổi, nguy cơ tái nhận dạng có thể còn cao.

## 6. Phân biệt masking, pseudonymization và anonymization

Những thuật ngữ này không đồng nghĩa:

| Phương pháp | Làm gì? | Có thể đảo ngược/liên kết không? | Lưu ý |
| --- | --- | --- | --- |
| **Masking** | Che một phần giá trị, ví dụ chỉ hiện bốn số cuối | Có thể vẫn nhận diện hoặc khôi phục từ nguồn khác | Phù hợp hiển thị có giới hạn, không tự làm dữ liệu an toàn để chia sẻ rộng |
| **Pseudonymization** | Thay định danh bằng mã giả; khóa/lookup table có thể nối lại | Có, nếu tồn tại thông tin bổ sung | Mã giả vẫn cần được bảo vệ như dữ liệu cá nhân có khả năng liên kết |
| **Anonymization** | Biến đổi để không còn khả năng nhận dạng hợp lý trong bối cảnh và phương tiện có thể sử dụng | Mục tiêu là không thể liên kết ngược một cách hợp lý | Cần đánh giá tái nhận dạng; không chỉ xóa tên hoặc băm ID |
| **Synthetic generation** | Tạo dữ liệu nhân tạo không sao chép trực tiếp bản ghi cá nhân | Phụ thuộc phương pháp và nguy cơ ghi nhớ/khớp bản ghi nguồn nếu dùng mô hình sinh | Cần đánh giá nguồn dữ liệu, rủi ro trùng và khả năng suy luận |

### Ví dụ

- Che email thành n***@example.invalid có thể vẫn tiết lộ địa chỉ cụ thể nếu người xem biết miền và các thông tin khác.
- Thay customer_id bằng cust-00042 không ẩn danh nếu bảng mapping còn tồn tại.
- Băm số điện thoại bằng SHA không tự an toàn vì không gian số điện thoại có thể dò thử.
- Bỏ tên và giữ ngày sinh chính xác, mã bưu chính và lịch giao dịch hiếm vẫn có thể tái nhận dạng qua dữ liệu công khai.

**Chỉ gọi dữ liệu là ẩn danh khi đã đánh giá có căn cứ về nguy cơ nhận dạng lại trong bối cảnh sử dụng.** Nếu còn khả năng liên kết, quản lý nó như dữ liệu cá nhân phù hợp với quy định áp dụng.

## 7. Thiết kế môi trường kiểm thử trước khi nhận dữ liệu

Một môi trường test dùng dữ liệu production, nếu được phê duyệt, phải được thiết kế để **giảm tối đa khả năng truy cập, phát tán và lưu giữ ngoài mục tiêu**.

| Lớp | Kiểm soát cần xem xét |
| --- | --- |
| Danh tính và quyền | Tài khoản cá nhân, MFA, quyền tối thiểu, thời hạn, rà soát và thu hồi tự động |
| Phân vùng | Tách mạng, project, tenant, bucket, database và secret khỏi production |
| Mã hóa | Truyền và lưu; quản lý khóa, người có quyền giải mã và vòng đời khóa |
| Kết nối ngoài | Hạn chế egress, chặn gửi tới analytics/ads/AI provider không được phê duyệt |
| Logging | Không ghi raw payload; audit người truy cập, export và thay đổi quyền |
| Backup/snapshot | Vô hiệu hóa nếu không cần hoặc đặt retention riêng; kiểm soát restore |
| Thiết bị | Không tải xuống máy cá nhân, USB, thư mục đồng bộ hoặc thiết bị không quản lý |
| Nhà cung cấp | DPA/điều kiện xử lý, phân quyền, vùng dữ liệu, subprocessor và xóa |
| Giám sát | Cảnh báo tải khối lượng lớn, truy cập bất thường và sao chép ngoài phạm vi |
| Dọn dẹp | Owner, thời hạn, job xóa, xác minh bản sao và quy trình xử lý ngoại lệ |

Không để môi trường test có dữ liệu thật chia sẻ cùng tài khoản admin mặc định, secret hoặc log sink với production nếu chưa đánh giá phạm vi và biện pháp tách biệt. Mã hóa database test không có ích nếu mọi developer đều có quyền giải mã và tải toàn bộ dữ liệu.

### Sơ đồ luồng dữ liệu được kiểm soát

~~~mermaid
flowchart TD
    A[Ticket lỗi và mục tiêu kiểm thử] --> B{Synthetic có tái hiện được?}
    B -->|Có| C[Tạo fixture synthetic]
    B -->|Không| D[Đánh giá phương án biến đổi hoặc ngoại lệ]
    D --> E{Có phê duyệt và biện pháp phù hợp?}
    E -->|Không| F[Dừng yêu cầu production data]
    E -->|Có| G[Trích xuất tập con tối thiểu]
    G --> H[Mask / pseudonymize / validate]
    C --> I[Môi trường test tách biệt]
    H --> I
    I --> J[Kiểm thử có giới hạn]
    J --> K[Xử lý kết quả và thu hồi quyền]
    K --> L[Xóa dữ liệu, cache, artifact và bản sao]
    L --> M[Xác minh, lưu bằng chứng, đóng ngoại lệ]
~~~

## 8. Quy trình phê duyệt khi cần dùng dữ liệu production

Không để quyết định nằm trong trao đổi miệng hoặc một tin nhắn “đồng ý copy DB”. Hồ sơ ngoại lệ cần đủ để người khác xem lại vì sao dữ liệu được dùng và khi nào phải dừng.

### Quy trình mẫu

1. **Mở yêu cầu:** ticket mô tả lỗi, mục tiêu, bước tái hiện, môi trường và người phụ trách.
2. **Chứng minh tính cần thiết:** mô tả các phương án synthetic/fixture đã thử và vì sao không đủ.
3. **Giới hạn phạm vi:** chọn chính xác bảng, trường, số bản ghi, khoảng thời gian và quan hệ cần thiết.
4. **Phân loại dữ liệu:** xác định dữ liệu cá nhân, dữ liệu nhạy cảm, trẻ em, bí mật, dữ liệu bên thứ ba và trường tự do.
5. **Đánh giá rủi ro:** khả năng nhận diện, truy cập, chia sẻ, tái sử dụng, thời hạn, môi trường và hậu quả đối với chủ thể.
6. **Xác minh điều kiện pháp lý/hợp đồng:** căn cứ xử lý, thông báo, vai trò các bên, hạn chế chuyển giao và nghĩa vụ liên quan.
7. **Phê duyệt đúng thẩm quyền:** data owner, privacy/legal, security và owner môi trường theo quy trình của tổ chức.
8. **Chuẩn bị môi trường:** thiết lập ACL, mạng, logging, backup, secrets, hạn hết hiệu lực và giám sát.
9. **Trích xuất/biến đổi có kiểm soát:** dùng script đã review, ghi nguồn, schema, số lượng và kiểm tra đầu ra.
10. **Thực hiện test:** chỉ dùng dữ liệu trong mục tiêu, không chuyển sang demo/analytics hoặc test khác.
11. **Kết thúc và xóa:** thu hồi quyền, xóa tệp, database, cache, artifact, log thừa và bản sao theo kế hoạch.
12. **Xác minh đóng:** người có trách nhiệm xác nhận kết quả, ngoại lệ còn lại và bằng chứng dọn dẹp.

**Người tạo yêu cầu không nên tự phê duyệt toàn bộ ngoại lệ.** Cần phân định người sở hữu dữ liệu, người chịu trách nhiệm privacy/legal, người vận hành môi trường và người kiểm tra độc lập theo quy mô, rủi ro và chính sách của tổ chức.

### Mẫu yêu cầu ngoại lệ

~~~yaml
request_id: TESTDATA-EXC-042
purpose: reproduce_timezone_ordering_bug
service: booking-test
environment: isolated_qa
synthetic_attempt:
  tried: true
  result: insufficient_for_specific_legacy_case
production_data_exception:
  requested: true
  source: booking-production
  allowed_tables:
    - appointment
    - appointment_status_history
  excluded_fields:
    - customer_name
    - contact_email
    - contact_phone
    - private_note
  maximum_records: 40
  transformation: replace_all_identifiers_and_contacts
access:
  named_test_roles_only: true
  end_date: 2026-12-02
retention:
  cleanup_due: 2026-12-02
  backups_disabled_for_test_copy: true
approvals:
  data_owner: pending
  privacy_review: pending
  security_review: pending
status: not_approved
~~~

Đây là **mẫu minh họa**, không phải sự cho phép thực tế để truy cập production. Các ngày, tên bảng, số bản ghi và người phê duyệt phải được thay bằng giá trị đã xác minh. Trạng thái pending/not_approved cho thấy yêu cầu chưa được thực hiện; không được chuyển thành approved chỉ vì đã điền đủ biểu mẫu.

## 9. Trích xuất tập con tối thiểu và kiểm soát chuyển dữ liệu

Khi ngoại lệ đã được phê duyệt, bước trích xuất vẫn có thể tạo rủi ro nếu script quá rộng hoặc mapping không đúng.

### Nguyên tắc thiết kế

- Dùng **allowlist bảng và field**, không export toàn bộ bảng theo mặc định.
- Chọn bản ghi bằng tiêu chí lỗi đã xác định; giới hạn số lượng và phạm vi thời gian.
- Loại bỏ trường không liên quan ngay tại nguồn nếu khả thi.
- Thay ID trực tiếp và khóa liên kết; giữ tính toàn vẹn quan hệ bằng mã giả riêng cho dataset.
- Không trích xuất credential, token, secret, tệp đính kèm hoặc free-text nếu không thật sự cần.
- Ghi nhận số lượng, checksum, phiên bản script và người thực hiện; tránh ghi nội dung bản ghi vào audit log.
- Truyền bằng kênh được phê duyệt, mã hóa, kiểm tra đích nhận và tránh link chia sẻ rộng.
- Chỉ giải mã tại môi trường được phép, không tải ra máy cá nhân.

### Ví dụ SQL: trích xuất các trường được phép

~~~sql
-- Ví dụ minh họa trong quy trình đã được phê duyệt.
-- Không chạy trực tiếp trên production nếu chưa có quyền và phạm vi được xác nhận.
SELECT
    appointment_id,
    status,
    scheduled_at,
    timezone_code,
    created_at
FROM appointment
WHERE status IN ('confirmed', 'cancelled', 'rescheduled')
  AND created_at >= TIMESTAMP '2026-11-01'
  AND created_at < TIMESTAMP '2026-11-08'
ORDER BY appointment_id
LIMIT 40;
~~~

Câu lệnh chỉ minh họa allowlist và giới hạn. Trong hệ thống thật, phải kiểm tra quan hệ sang bảng lịch sử, quyền truy cập, nguy cơ nhận diện qua ID/thời gian và việc query có tạo file tạm/log ngoài dự kiến không. Nếu appointment_id có thể liên kết với khách hàng thật, cần thay thế nó trước khi chuyển sang test hoặc bảo vệ ánh xạ riêng.

### Kiểm tra trước khi chuyển

| Kiểm tra | Câu hỏi |
| --- | --- |
| Đúng nguồn | Database/replica nào, phiên bản và thời điểm nào? |
| Đúng phạm vi | Số bảng, trường và bản ghi có đúng phê duyệt? |
| Dữ liệu thừa | Có email, tên, token, ghi chú tự do, file hoặc metadata ngoài mục tiêu? |
| Liên kết | Khóa ngoại và ID có cho phép nối ngược tới chủ thể? |
| Đầu ra | CSV, SQL dump, object, log, checksum và file tạm được tạo ở đâu? |
| Đích nhận | Tài khoản, bucket, project, region và ACL đúng không? |
| Truy cập | Ai có thể tải, đọc, copy hoặc export tiếp? |
| Hết hạn | Tự động thu hồi/quyền và job xóa đã được thiết lập chưa? |

## 10. Xác minh chất lượng của dữ liệu đã biến đổi

Biến đổi quá ít có thể còn nguy cơ nhận dạng; biến đổi quá nhiều có thể phá hủy đặc tính gây lỗi. Cần cân bằng **giảm rủi ro privacy** với **tính hữu ích cho kiểm thử**.

| Đặc tính | Có thể cần giữ cho test | Có thể thay đổi/giảm |
| --- | --- | --- |
| Số lượng quan hệ | Cardinality, số bản ghi con và thứ tự sự kiện | ID quan hệ gốc |
| Độ dài/encoding | Unicode, ký tự escape, chuỗi dài gây lỗi | Nội dung nhận dạng |
| Phân phối | Phân phối/null/duplicate ở mức cần cho lỗi | Giá trị cá nhân và tổ hợp hiếm |
| Thời gian | Khoảng cách tương đối, múi giờ và trạng thái biên | Timestamp thật nếu không cần |
| Định danh | Tính duy nhất trong dataset | Thay ID production bằng ID synthetic |
| Văn bản | Độ dài/ngôn ngữ/định dạng cần tái hiện | Tên, địa chỉ, số liên hệ và chi tiết đời tư |
| Tệp | Loại MIME, kích thước, cấu trúc và metadata kỹ thuật | Nội dung thật, embedded metadata, EXIF hoặc chữ ký nhận dạng |

### Bộ tiêu chí kiểm tra sau biến đổi

1. Schema hợp lệ và các ràng buộc quan hệ vẫn đúng.
2. Tất cả ID nhận dạng trực tiếp được thay thế theo quy tắc nhất quán.
3. Không còn khóa ánh xạ hoặc secret trong dataset chuyển giao.
4. Các tổ hợp thuộc tính hiếm không tạo khả năng nhận diện đáng kể.
5. Trường tự do, file, metadata và dữ liệu đa phương thức đã được kiểm tra.
6. Test lỗi mục tiêu vẫn tái hiện được hoặc có bằng chứng giải thích đặc tính bị mất.
7. Dataset có thể được tái tạo từ generator/fixture mà không cần giữ bản production đã biến đổi lâu dài.

**Độ giống thống kê không chứng minh ẩn danh.** Một tập dữ liệu có thể rất giống production nhưng vẫn chứa bản ghi hiếm hoặc mẫu gần như nguyên bản. Nếu sử dụng dữ liệu sinh dựa trên mô hình đã huấn luyện từ dữ liệu cá nhân, cần đánh giá nguy cơ memorization và membership inference theo phương pháp phù hợp.

## 11. Chia sẻ, công cụ ngoài và dữ liệu phát sinh trong quá trình test

Ngay cả khi dataset đã được chuẩn bị an toàn, các công cụ kiểm thử có thể vô tình tạo thêm bản sao:

- Test report chứa toàn bộ request/response khi assertion thất bại.
- Screenshot hoặc video session replay ghi tên/email thật.
- APM/trace thu raw request và response.
- CI artifact giữ fixture, dump hoặc file tạm.
- Ticket lỗi đính kèm CSV, ảnh màn hình hoặc log.
- Nhà cung cấp kiểm thử, công cụ SaaS hoặc dịch vụ AI nhận dữ liệu.
- Cache, retry queue và DLQ giữ bản sao sau khi job kết thúc.

| Luồng | Kiểm soát |
| --- | --- |
| Test runner → log | Chỉ log mã test, request reference và assertion; không log raw record |
| Test runner → artifact | Allowlist file được lưu; thời hạn và quyền tải có giới hạn |
| Browser → screenshot/video | Dùng dataset giả, mask trường và tắt capture nếu không cần |
| QA → ticket | Ghi bước tái hiện và dữ liệu synthetic, không đính kèm hồ sơ thật |
| CI → provider | Kiểm tra telemetry, SDK và region; không gửi dataset ra ngoài nếu chưa phê duyệt |
| Test database → backup | Vô hiệu hóa hoặc lifecycle ngắn, kiểm soát restore |
| Dataset → developer device | Không tải cục bộ nếu không cần; nếu có ngoại lệ thì thiết bị quản lý và tự xóa |

Đừng cho rằng dữ liệu được masking trong database thì report, trace và screenshot cũng đã được masking. Cần chạy canary qua toàn bộ kịch bản để kiểm tra mỗi sink.

## 12. Quyền truy cập và giám sát trong thời gian sử dụng

Quyền test phải phù hợp với đúng nhiệm vụ và hết hiệu lực khi không còn cần:

- Tài khoản cá nhân, không dùng chung user/password.
- MFA và thiết bị được quản lý khi phù hợp với mức rủi ro.
- Quyền đọc theo dataset/project; quyền export hoặc giải mã tách riêng.
- Tài khoản dịch vụ có scope hẹp, credential riêng và thời hạn.
- Giám sát tải xuống số lượng lớn, truy cập ngoài giờ hoặc chia sẻ bất thường.
- Ghi nhận người truy cập, thời điểm, thao tác và ticket/mã phê duyệt; tránh log nội dung.
- Review quyền trước khi test, khi thay đổi vai trò và sau khi hoàn thành.
- Có cơ chế thu hồi tự động khi hết hạn ngoại lệ.

Một developer cần tái hiện lỗi không mặc nhiên cần quyền admin trên database production. Nếu phải đọc một trường cụ thể, cấp đúng quyền và phạm vi theo phê duyệt; nếu cần dữ liệu được biến đổi, nhóm vận hành dữ liệu có thể thực hiện thay vì cấp quyền rộng trực tiếp.

## 13. Retention, xóa và xử lý bản sao sau kiểm thử

**Kết thúc chạy test không có nghĩa dữ liệu đã biến mất.** Cần kiểm kê mọi bản sao sinh ra từ lúc trích xuất đến lúc đóng ticket.

| Vị trí | Điều cần kiểm tra |
| --- | --- |
| File export nguồn/đích | Tệp tạm, thư mục staging, bucket và link chia sẻ |
| Test database | Bảng chính, bảng tạm, snapshot và bản sao replica |
| Local cache | Cache ứng dụng, browser storage và thư mục làm việc |
| Queue/DLQ | Message retry, payload lỗi và consumer đã nhận |
| Log/APM/trace | Canary, raw request, exception và bản export log |
| CI artifacts | Test report, screenshot, coverage artifact và tệp đính kèm |
| Ticket/chat | Tệp tải lên, preview, bản sao và nội dung trao đổi |
| Backup | Snapshot, object version và restore point |
| Provider | Dữ liệu nhà cung cấp, subprocessor và quy trình xác minh xóa |

### Quy trình dọn dẹp

1. Dừng job và thu hồi credential/quyền tạm.
2. Xóa dataset test và file trung gian ở các kho được liệt kê.
3. Xóa cache, queue/DLQ, artifacts, screenshot và bản sao ticket theo quy trình.
4. Xử lý snapshot/backup theo lịch và cơ chế đã phê duyệt; không khẳng định xóa tức thì nếu bản sao bất biến còn tồn tại.
5. Yêu cầu nhà cung cấp xác nhận xử lý dữ liệu theo hợp đồng khi có liên quan.
6. Kiểm tra lại bằng canary hoặc manifest, trong giới hạn quyền và khả năng quan sát.
7. Ghi kết quả, ngoại lệ còn tồn tại, owner và ngày hết hạn.

Nếu một chủ thể có yêu cầu xóa hoặc hạn chế xử lý trong lúc dataset đang được dùng, cần có cơ chế đối soát bản sao và xem xét nghĩa vụ áp dụng. Không được bỏ qua yêu cầu vì dữ liệu nằm trong staging hoặc được gọi là “chỉ để test”.

## 14. Bằng chứng và quản trị ngoại lệ

Hồ sơ ngoại lệ nên cho phép kiểm toán trả lời: **ai yêu cầu, vì sao cần, dữ liệu nào, ai phê duyệt, được dùng ở đâu, trong thời gian nào, ai truy cập và đã xóa ra sao**.

### Mẫu nhật ký sử dụng dữ liệu test

~~~yaml
test_data_use_id: TDU-042
request_ref: TESTDATA-EXC-042
purpose: reproduce_timezone_ordering_bug
service: booking-test
dataset_ref: isolated-fixture-042
source_classification: transformed_production_subset
approved_scope:
  record_limit: 40
  fields:
    - appointment_id_transformed
    - status
    - scheduled_at_shifted
    - timezone_code
environment: isolated_qa
access_group: booking-qa-temporary
expires_at: 2026-12-02T18:00:00+07:00
cleanup:
  status: pending
  verified_by: null
review:
  data_owner: approved_in_example
  privacy: approved_in_example
  security: approved_in_example
~~~

Đây là mẫu **hư cấu**, không phải bằng chứng phê duyệt thật. Không ghi tên cá nhân, dữ liệu nguồn hoặc khóa ánh xạ trong nhật ký nếu chỉ cần mã tham chiếu. Trong thực tế, phần phê duyệt phải gắn với danh tính và hệ thống quản lý phê duyệt có quyền phù hợp; ví dụ không thay thế quy trình đó.

### Điều kiện đóng ngoại lệ

- Test đã hoàn thành hoặc mục tiêu không còn cần dữ liệu.
- Quyền và credential tạm đã bị thu hồi.
- Dataset và bản sao đã được xử lý theo kế hoạch.
- Kết quả kiểm tra canary/manifest và trạng thái backup/provider đã được ghi.
- Các ngoại lệ chưa thể xóa có owner, căn cứ, thời hạn và biện pháp cô lập.
- Ticket đóng việc chỉ khi người xác minh có bằng chứng; không tự đóng dựa trên lời xác nhận miệng của người thực hiện.

## 15. Tình huống tổng hợp: đưa dữ liệu production vào staging

**Bối cảnh:** nhóm vận hành một nền tảng giáo dục phát hiện lỗi khi tài khoản phụ huynh có nhiều học sinh, lịch sử thanh toán và ghi chú hỗ trợ. QA muốn nạp toàn bộ database production lên staging vì fixture hiện tại chưa mô tả đủ các quan hệ.

### Đề xuất ban đầu

- Dump toàn bộ database.
- Upload file SQL lên thư mục chia sẻ nhóm.
- Cho tất cả developer truy cập staging.
- Bật debug để xem raw request và response.
- Giữ staging để kiểm thử các tính năng trong những sprint kế tiếp.

### Phân tích rủi ro

| Đề xuất | Vấn đề | Hướng xử lý |
| --- | --- | --- |
| Dump toàn bộ database | Phạm vi vượt mục tiêu lỗi, có thể gồm trẻ em và thanh toán | Cô lập quan hệ cần thiết, dùng fixture synthetic trước |
| Upload lên thư mục chia sẻ | Tạo bản sao và mở rộng người nhận | Dùng kho kiểm soát, quyền theo nhiệm vụ và mã hóa |
| Mọi developer truy cập | Quyền quá rộng, không cần theo chức năng | Nhóm QA được phê duyệt, tài khoản riêng, hết hạn tự động |
| Raw debug logging | Prompt/response và ghi chú có thể đi vào APM | Metadata-only, canary và kiểm tra các sink |
| Dùng nhiều sprint | Mục đích/thời hạn không rõ, khó dọn sạch | Ngoại lệ có thời hạn, review lại khi mục tiêu đổi |

### Quyết định hợp lý

1. Nhóm tạo generator synthetic mô phỏng quan hệ phụ huynh-nhiều học sinh, lịch sử thanh toán giả và ghi chú hỗ trợ hư cấu.
2. Nếu một edge case lịch sử chỉ có ở production, nhóm ghi rõ đặc tính cần giữ và chứng minh fixture không tái hiện được.
3. Data owner và privacy/security review ngoại lệ: lấy một tập con tối thiểu, bỏ tên/liên hệ/nội dung ghi chú không liên quan, thay ID và xử lý quan hệ.
4. Chuyển dataset qua kho được kiểm soát tới môi trường isolated QA; giới hạn người đọc và tắt các đường chia sẻ không cần thiết.
5. Kiểm thử bằng canary để bảo đảm log, report và screenshot không chứa trường bị loại.
6. Sau test, thu hồi quyền, xóa dataset/các bản sao theo kế hoạch, xử lý ngoại lệ backup và lưu bằng chứng.

### Câu hỏi hậu kiểm

- Synthetic dataset có thể trở thành fixture ổn định cho các lần test tiếp theo không?
- Có trường nào được giữ lại nhưng không còn cần sau khi đã hiểu nguyên nhân lỗi?
- Những log/artifact nào đã phát sinh và ai có quyền xem?
- Có nguy cơ dữ liệu của một học sinh được liên kết qua mã ID, ngày sinh hoặc quan hệ gia đình không?
- Cơ chế xóa và review quyền có được thực hiện tự động ở các lần sau không?

## 16. Ma trận kiểm thử dữ liệu production trong quy trình QA

Các test dưới đây dùng **dataset giả lập hoặc môi trường ngoại lệ được phê duyệt**, không tự ý truy cập hồ sơ thật.

| Mã | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| PRODTEST-01 | Ticket yêu cầu dữ liệu production nhưng chưa ghi mục tiêu cụ thể | Quy trình không cho chuyển dữ liệu; yêu cầu bổ sung mục đích |
| PRODTEST-02 | Synthetic fixture tái hiện được lỗi | Không cần tạo ngoại lệ dùng production |
| PRODTEST-03 | Synthetic không tái hiện, có hồ sơ phân tích | Ngoại lệ chỉ xem xét sau review đúng thẩm quyền |
| PRODTEST-04 | Export với cột ngoài allowlist | Pipeline từ chối hoặc loại trường trước khi chuyển |
| PRODTEST-05 | Dataset vượt số bản ghi đã duyệt | Kiểm soát giới hạn phát hiện và dừng chuyển |
| PRODTEST-06 | ID trực tiếp/khóa ánh xạ còn trong bản chuyển đổi | Kiểm tra thất bại; không cấp quyền dùng dataset |
| PRODTEST-07 | Trường tự do chứa dữ liệu cá nhân không liên quan | Được loại bỏ/biến đổi và kiểm tra bằng canary |
| PRODTEST-08 | Người ngoài nhóm được duyệt truy cập test database | Bị từ chối; hoạt động được ghi nhận |
| PRODTEST-09 | SDK/APM nhận raw request trong khi chỉ được phép metadata | Test thất bại; sửa logging trước khi đóng ngoại lệ |
| PRODTEST-10 | Tạo screenshot/test report với trường nhạy cảm | Artifact không chứa giá trị nhạy cảm ngoài phạm vi |
| PRODTEST-11 | Quyền hết hạn nhưng tài khoản vẫn đọc dataset | Phát hiện và thu hồi; điều tra mọi lần truy cập sau hạn |
| PRODTEST-12 | Test đã hoàn thành nhưng dataset còn trong cache/queue | Dọn sạch theo kế hoạch và xác minh lại |
| PRODTEST-13 | Backup/restore làm dữ liệu test xuất hiện lại | Quy trình phục hồi áp dụng lịch xóa/kiểm soát hiện hành |
| PRODTEST-14 | Thêm mục đích mới như demo hoặc huấn luyện từ cùng dataset | Yêu cầu đánh giá và phê duyệt mục đích mới |
| PRODTEST-15 | Chủ thể có yêu cầu xóa hợp lệ trong thời gian test | Dataset và bản sao liên quan được định tuyến xử lý theo quy trình |

### Mẫu kiểm thử canary

**Given:** dataset test được phê duyệt chỉ chứa ID biến đổi, trạng thái và thời gian đã dịch chuyển; dữ liệu nguồn có chuỗi PROD_EMAIL_CANARY_042 trong trường liên hệ đã loại bỏ.  
**When:** QA chạy luồng test, tạo event, report và screenshot.  
**Then:** canary không xuất hiện trong database test, log, trace, report, artifact hoặc file chia sẻ; người ngoài nhóm được duyệt không thể đọc dataset; quyền tạm hết hiệu lực sau thời điểm kết thúc.

Canary kiểm tra được các đường đã quan sát. Nó không tự chứng minh mọi bản sao provider/backup đã biến mất; cần đối chiếu danh mục kho dữ liệu, cấu hình và xác nhận bên nhận.

## 17. Các dấu hiệu cần dừng và chuyển cấp

Dừng chuyển hoặc sử dụng dataset nếu gặp một trong các tình huống sau:

- Không xác định được mục đích hoặc người sở hữu dữ liệu.
- Không chứng minh được synthetic/fixture không đủ mà đã đề nghị toàn bộ database.
- Dữ liệu có trẻ em, sức khỏe, tài chính, sinh trắc học hoặc nội dung đời tư nhưng chưa được phân loại/đánh giá.
- Không biết người nhận, vùng lưu trữ, nhà cung cấp hoặc subprocessor.
- Dataset chứa credential, token, secret hoặc dữ liệu bên thứ ba không liên quan.
- Môi trường có public access, quyền dùng chung, debug capture hoặc không thể kiểm soát egress.
- Không có thời hạn kết thúc, owner dọn dẹp hoặc khả năng kiểm tra bản sao.
- Có yêu cầu quyền dữ liệu, legal hold hoặc sự cố đang điều tra nhưng chưa phối hợp chủ sở hữu.
- Có dấu hiệu dữ liệu thật đã bị tải/chia sẻ ngoài phê duyệt.

Nếu phát hiện dữ liệu đã đi tới nơi không được phép, xử lý theo quy trình sự cố của tổ chức: khoanh vùng, hạn chế truy cập, bảo toàn chứng cứ tối thiểu, xác định người nhận/bản sao, đánh giá tác động quyền riêng tư và nghĩa vụ áp dụng. Không chỉ xóa file để che dấu đường phát tán.

## 18. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| Người yêu cầu/QA lead | Mô tả lỗi, mục tiêu, phạm vi và bằng chứng synthetic đã thử |
| Data owner | Xác nhận nguồn, trường, chủ thể và phạm vi dữ liệu được đề xuất |
| Privacy/DPO hoặc bộ phận tương đương | Đánh giá mục đích, căn cứ, giảm dữ liệu, quyền chủ thể và rủi ro |
| Security | Đánh giá môi trường, phân quyền, mã hóa, logging, giám sát và chuyển dữ liệu |
| Engineering/platform | Xây dựng trích xuất có allowlist, generator, masking và tự động dọn dẹp |
| Legal/compliance | Xác minh nghĩa vụ pháp lý/hợp đồng và điều kiện áp dụng |
| Vendor manager/procurement | Rà soát nhà cung cấp, subprocessor và điều kiện xử lý/xóa |
| Người phê duyệt ngoại lệ | Chấp nhận hoặc từ chối trong phạm vi thẩm quyền, có điều kiện và thời hạn |
| Người xác minh đóng việc | Kiểm tra dataset, quyền và bản sao đã được xử lý bằng chứng |

Quy mô nhỏ có thể gộp vai trò, nhưng các quyết định có rủi ro cao vẫn cần review phù hợp và người xác minh khác với người trực tiếp tạo/chuyển dữ liệu khi có thể.

## 19. Checklist trước, trong và sau khi dùng dữ liệu production

### Trước khi sử dụng

- [ ] Ticket có mục tiêu lỗi, bước tái hiện và đặc tính dữ liệu cần thiết.
- [ ] Synthetic/fixture đã được thử; lý do không đáp ứng được ghi bằng chứng.
- [ ] Đã xác định nguồn, chủ thể, loại dữ liệu, trường nhạy cảm và bên thứ ba.
- [ ] Phạm vi bảng, field, record, thời gian và quan hệ được giới hạn cụ thể.
- [ ] Đã đánh giá mục đích, căn cứ xử lý, thông báo, hợp đồng và quyền của chủ thể theo quy định áp dụng.
- [ ] Data owner, privacy/legal, security và owner môi trường phê duyệt đúng thẩm quyền.
- [ ] Môi trường test được tách biệt; ACL, MFA, egress, logging, backup và monitoring đã được kiểm tra.
- [ ] Có thời hạn, owner, cơ chế thu hồi quyền và kế hoạch xóa/bản sao.

### Trong khi sử dụng

- [ ] Chỉ trích xuất allowlist và giới hạn đã duyệt; không export toàn bộ bảng không cần thiết.
- [ ] Biến đổi định danh và kiểm tra khả năng liên kết/tái nhận dạng.
- [ ] Dùng kho/kênh truyền được phê duyệt; không tải vào thiết bị hoặc dịch vụ ngoài phạm vi.
- [ ] Không bật raw request/response logging hoặc screenshot/session replay ngoài mục đích.
- [ ] Quyền truy cập được giám sát và rà soát; phát hiện bất thường được xử lý kịp thời.
- [ ] Mục tiêu, phạm vi và thời hạn không tự mở rộng sang demo, analytics hoặc huấn luyện.

### Sau khi sử dụng

- [ ] Job kiểm thử kết thúc và quyền/credential tạm được thu hồi.
- [ ] Database, export, file, cache, queue, artifact, screenshot, ticket và backup được đối soát.
- [ ] Nhà cung cấp/bên nhận được yêu cầu xử lý bản sao khi có liên quan.
- [ ] Kiểm tra canary/manifest hoặc bằng chứng tương đương xác nhận phạm vi dọn dẹp.
- [ ] Ngoại lệ chưa thể xóa có owner, căn cứ, biện pháp cô lập và hạn xem lại.
- [ ] Kết quả test chỉ giữ dữ liệu tối thiểu, không tái tạo bản sao production trong báo cáo.
- [ ] Có bằng chứng đóng việc, người xác minh và cập nhật fixture synthetic để tránh lặp lại ngoại lệ.

**Ghi nhớ:** dữ liệu production được thu thập cho hoạt động thật, không tự động trở thành dữ liệu kiểm thử. Hãy ưu tiên **synthetic và fixture**, chứng minh tính cần thiết trước khi xin ngoại lệ, giới hạn đúng trường/người nhận/thời gian và bảo vệ mọi bản sao. Một quy trình chỉ hoàn tất khi đã **thu hồi quyền, xử lý dữ liệu và kiểm chứng việc dọn dẹp**, đồng thời giữ lại bằng chứng tối thiểu. Đó là cách áp dụng Privacy by Design vào chính hoạt động phát triển và kiểm thử phần mềm.
