# Phát hiện và quản lý finding

> **Chương:** Đánh giá và audit  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và thực hiện quyền chủ thể dữ liệu đến Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **finding** trong kiểm toán/đánh giá quyền riêng tư, phân biệt finding với quan sát, rủi ro, giả thuyết, lỗ hổng kỹ thuật, sự cố và đề xuất cải tiến.
2. Phát hiện vấn đề dựa trên **tiêu chí đánh giá, tình trạng thực tế, bằng chứng và tác động** thay vì nhận xét cảm tính.
3. Thiết kế kiểm tra cho các lĩnh vực quan trọng: mục đích xử lý, giảm thu thập, quyền chủ thể, chia sẻ, kiểm soát truy cập, thời hạn lưu, xóa dữ liệu, bên xử lý và DPIA/PIA.
4. Viết finding **cụ thể, kiểm chứng được và có thể giao việc**, gồm điều kiện vi phạm, phạm vi, nguyên nhân gốc giả định, mức độ rủi ro và hành động mong đợi.
5. Quản lý vòng đời **ghi nhận → xác minh → phân loại → giao owner → khắc phục → kiểm tra lại → đóng hoặc mở lại**, với mốc thời gian và dấu vết phê duyệt.
6. Xác minh tính hiệu quả của biện pháp sửa lỗi và phòng ngừa tái diễn; không đóng finding chỉ vì đã phát hành một bản vá hoặc cập nhật chính sách.
7. Bảo vệ dữ liệu cá nhân trong quá trình audit và báo cáo, tránh biến kho bằng chứng thành nguồn rò rỉ mới.

## 2. Finding là gì và vì sao phải quản lý?

Trong kiểm toán, một **finding** là vấn đề được phát hiện khi so sánh **thực tế có bằng chứng** với **tiêu chí yêu cầu hoặc kỳ vọng kiểm soát đã xác định**. Finding có thể là điểm **không phù hợp**, khoảng trống kiểm soát hoặc một tình trạng gây rủi ro cần được xử lý.

Ví dụ:

- **Tiêu chí:** các bản ghi vị trí chi tiết phục vụ định tuyến giao hàng phải được xóa theo lịch giữ đã phê duyệt khi không còn cần thiết.
- **Tình trạng thực tế:** tại thời điểm lấy mẫu, nhiều bản ghi vị trí của những chuyến đã kết thúc vẫn có thể truy vấn trong kho phân tích sau mốc thời hạn.
- **Bằng chứng:** truy vấn trên môi trường đã được cấp quyền, cấu hình TTL, mẫu định danh giả hoặc kết quả đếm, hồ sơ quyết định retention.
- **Hệ quả:** dữ liệu tồn lưu ngoài mục đích có thể tăng khả năng theo dõi hoặc lộ thông tin di chuyển.
- **Finding:** kiểm soát xóa dữ liệu vị trí chưa được thực thi nhất quán tại kho phân tích; cần xác định phạm vi, nguyên nhân và khắc phục.

**Lưu ý:** một quan sát chưa đủ bằng chứng hoặc chưa đối chiếu tiêu chí không nên tự động được gọi là “vi phạm pháp luật”. Auditor cần tách **sự kiện đã xác minh**, **nghi vấn cần điều tra** và **kết luận pháp lý** theo vai trò của mình.

### 2.1. Phân biệt những khái niệm gần nhau

| Thuật ngữ | Ý nghĩa | Ví dụ trong quyền riêng tư |
|---|---|---|
| **Observation (quan sát)** | Thông tin đáng chú ý, chưa nhất thiết là sai | Một SDK được nhúng vào trang mới |
| **Audit evidence (bằng chứng)** | Thông tin có thể kiểm tra để hỗ trợ kết luận | Danh sách request mạng khi chưa lựa chọn analytics |
| **Audit criterion (tiêu chí)** | Yêu cầu/chính sách/điều kiện dùng để đối chiếu | SDK tùy chọn không được kích hoạt trước khi đáp ứng điều kiện sử dụng |
| **Finding** | Khoảng cách hoặc vấn đề được xác nhận từ đối chiếu | SDK đã gửi ID thiết bị trước bước kiểm tra lựa chọn được yêu cầu |
| **Nonconformity (không phù hợp)** | Không đáp ứng yêu cầu cụ thể | Service thiếu cơ chế xóa theo chính sách bắt buộc |
| **Risk (rủi ro)** | Khả năng và hậu quả đối với mục tiêu hoặc quyền của cá nhân | Dữ liệu thừa có thể làm tăng nguy cơ hồ sơ hóa hành vi |
| **Incident (sự cố)** | Sự kiện thực tế ảnh hưởng hoặc đe dọa an toàn dữ liệu | Token bị dùng trái phép để tải hồ sơ khách hàng |
| **Recommendation** | Hành động được đề nghị | Tách luồng analytics và bổ sung kiểm tra điều kiện trước khi gửi |
| **Corrective action (hành động khắc phục)** | Sửa nguyên nhân của vấn đề để tránh tái diễn | Bổ sung gate trong SDK loader và test bảo vệ trong CI |

Một finding có thể liên quan đến sự cố, nhưng **quy trình audit không thay thế ứng phó sự cố**. Nếu trong lúc kiểm tra thấy dữ liệu đang bị lộ hoặc bị truy cập trái phép, phải kích hoạt quy trình ứng phó phù hợp ngay; không chờ chu kỳ họp để lập báo cáo.

### 2.2. Vì sao hệ thống quản lý finding quan trọng?

Nếu finding chỉ nằm trong email hoặc slide, tổ chức dễ gặp:

- Cùng lỗi xuất hiện ở nhiều service mà không có owner điều phối.
- Mức độ rủi ro bị phân loại theo cảm tính.
- Hành động khắc phục chỉ giải quyết triệu chứng, chưa xử lý nguyên nhân.
- Finding bị đánh dấu “done” dù dữ liệu thừa vẫn ở cache, log hoặc đối tác.
- Mốc xử lý trễ không được báo cho người ra quyết định.
- Audit lặp lại không biết thay đổi nào đã thực sự hiệu quả.
- Kho bằng chứng vô tình chứa ảnh màn hình, hồ sơ thật và file export nhạy cảm không được bảo vệ.

Quản lý finding là **vòng phản hồi của Privacy by Design**: từ bằng chứng kiểm tra đưa vào thay đổi thiết kế, vận hành và cơ chế theo dõi liên tục.

## 3. Bắt đầu từ phạm vi và tiêu chí đánh giá

Trước khi tìm finding, người đánh giá phải biết **đối tượng, kỳ thời gian, hệ thống, người nhận dữ liệu và yêu cầu áp dụng**. Không thể tuyên bố “hệ thống không tuân thủ” nếu chỉ kiểm tra một endpoint và không làm rõ phạm vi.

### 3.1. Xác định phạm vi

Một kế hoạch audit quyền riêng tư thường mô tả:

- **Mục tiêu:** kiểm tra hiệu quả xóa dữ liệu, thực thi quyền chủ thể, tối thiểu hóa thu thập, chia sẻ hoặc một nhóm kiểm soát khác.
- **Đơn vị/hệ thống:** ứng dụng web, mobile, API, microservices, data warehouse, công cụ hỗ trợ, các đối tác.
- **Loại dữ liệu:** tài khoản, định danh, hành vi, vị trí, sinh trắc, sức khỏe, thanh toán và dữ liệu suy luận.
- **Thời gian xem xét:** khoảng kỳ xử lý, phiên bản sản phẩm, kỳ audit và mốc cấu hình.
- **Vai trò:** bên quyết định mục đích, bên xử lý theo hợp đồng, service owner, quản trị dữ liệu và auditor.
- **Giới hạn:** hệ thống không có quyền audit, log thiếu, nhà cung cấp không hỗ trợ trích xuất; phải nêu rõ để không suy ra đã bao phủ đầy đủ.
- **Quy trình sử dụng chứng cứ:** cách yêu cầu, cấp quyền, giữ, chia sẻ và xóa mẫu dữ liệu audit.

### 3.2. Nguồn tiêu chí

| Nguồn | Ví dụ tiêu chí | Cách xử lý khi đối chiếu |
|---|---|---|
| Pháp luật áp dụng | Điều kiện xử lý, thông báo, quyền, lưu giữ và nghĩa vụ theo vai trò | Kiểm tra phiên bản hiệu lực, phạm vi quốc gia, đối tượng và tư vấn của người có thẩm quyền |
| Chính sách nội bộ đã phê duyệt | Log nhạy cảm phải theo TTL và quyền truy cập cụ thể | Xác định ngày hiệu lực, owner và ngoại lệ đã duyệt |
| Hợp đồng với bên xử lý | Dữ liệu chỉ được dùng cho mục đích xác định, hỗ trợ xóa và trả kết quả | Kiểm tra nghĩa vụ, phạm vi và bằng chứng thực thi |
| Thiết kế sản phẩm / DPIA / PIA | Dữ liệu analytics được giảm chi tiết, chỉ bật SDK khi đáp ứng điều kiện | So sánh thực tế với giả định, kiểm soát và rủi ro còn lại đã chấp thuận |
| Hợp đồng API và data inventory | Mỗi service chỉ nhận trường phục vụ mục đích của nó | Đối chiếu schema, event, log và dữ liệu thực nhận |
| Tiêu chuẩn hoặc khung quản trị đã chọn | Yêu cầu kiểm soát, trách nhiệm, quản lý rủi ro và cải tiến | Không mặc định mọi tiêu chuẩn là nghĩa vụ pháp lý; xét phạm vi được tổ chức áp dụng |

**Không nên viện dẫn một điều luật không được xác minh** trong finding chỉ để tăng mức độ nghiêm trọng. Khi chưa rõ yêu cầu pháp lý, ghi rõ “cần Legal/Privacy xác nhận tiêu chí” và dựa trên tiêu chí nội bộ có hiệu lực nếu thích hợp.

### 3.3. Tiêu chí phải kiểm thử được

“Ứng dụng cần bảo vệ quyền riêng tư tốt” quá mơ hồ để tạo finding có thể đóng. Tiêu chí cụ thể hơn:

- “Endpoint `GET /orders/{id}` phải kiểm tra người gọi có quyền với đối tượng trước khi trả dữ liệu.”
- “SDK analytics tùy chọn không gửi sự kiện khi lựa chọn hiện tại không cho phép xử lý.”
- “Bản ghi không còn cần cho mục đích và hết thời hạn đã phê duyệt phải được xử lý ở cả nguồn và kho phân tích.”
- “Yêu cầu đính chính được đồng bộ tới các read model liên quan hoặc có trạng thái chờ minh bạch.”

Một tiêu chí tốt mô tả **hành vi/điều kiện mong đợi**, có chủ sở hữu, nguồn xác nhận và cách kiểm chứng.

## 4. Tìm finding từ những lớp bằng chứng nào?

Không thể chỉ phỏng vấn đội sản phẩm rồi kết luận các kiểm soát đang chạy. Cần **nhiều loại bằng chứng**, nhất là khi hệ thống phân tán.

| Nguồn | Câu hỏi audit | Ví dụ bằng chứng ít xâm phạm |
|---|---|---|
| Data inventory / sơ đồ luồng | Dữ liệu nào đi đâu, theo mục đích nào? | Sơ đồ, schema và danh sách bên nhận không chứa hồ sơ thật |
| API / application config | Có kiểm tra object/tenant/purpose không? | Contract, unit/integration test, quyết định policy |
| Storage / DB / object store | Bản sao và TTL có đúng không? | Query đếm theo thời hạn, thống kê object, cấu hình retention |
| Identity / IAM | Ai có quyền đọc và quyền cao có được rà soát? | Role matrix, lịch sử thay đổi quyền đã rút gọn |
| Cookie / SDK / network | Dữ liệu có gửi ra trước điều kiện lựa chọn không? | Traces từ tài khoản thử, endpoint và field name |
| Quyền chủ thể | Export/correction/deletion có thực hiện đầu cuối không? | Trạng thái yêu cầu giả, kết quả các service, kiểm thử riêng |
| DPIA/PIA | Rủi ro và biện pháp cam kết đã được thực hiện chưa? | Bản đánh giá được duyệt và bằng chứng triển khai |
| Logging / tracing | Có ghi PII/token không cần thiết không? | Schema log, cấu hình lọc, mẫu giả đã redaction |
| Vendor / processor | Đối tác dùng và giữ dữ liệu ra sao? | Hợp đồng, xác nhận xử lý, kết quả kiểm tra theo phạm vi |
| Backup / restore | Dữ liệu đã sửa/xóa có hồi sinh sau phục hồi không? | Biên bản diễn tập bằng fixture giả và kết quả đối soát |

**Evidence ≠ screenshot nhiều dữ liệu.** Một bản ảnh chụp lỗi đã che thông tin hoặc kết quả kiểm thử tổng hợp có thể đủ khi đối chiếu với audit trace trong kho hạn chế. Chỉ thu thập bản ghi thật nếu thật sự cần và có phê duyệt phù hợp.

## 5. Phương pháp phát hiện finding có thể tái lập

### 5.1. Kết hợp phỏng vấn, rà soát thiết kế và thử nghiệm thực tế

Một cuộc audit hiệu quả thường dùng:

1. **Inquiry:** phỏng vấn owner về quy trình, thời hạn, lựa chọn và ngoại lệ.
2. **Inspection:** đọc tiêu chí đã phê duyệt, cấu hình, hợp đồng, schema, bản ghi quyết định.
3. **Observation:** quan sát người vận hành thao tác hoặc cách UI thực hiện quyền.
4. **Reperformance:** auditor thực hiện lại kiểm tra trong môi trường được phê duyệt.
5. **Sampling:** chọn mẫu giao dịch/yêu cầu theo phương pháp có lý do và kiểm tra kết quả.
6. **Cross-check:** đối chiếu cùng một sự kiện qua API, DB, log, cache và phản hồi đối tác.

Phỏng vấn chỉ cho biết “quy trình được mô tả thế nào”; cấu hình chỉ cho biết “hệ thống được thiết kế ra sao”; thử nghiệm và hậu điều kiện giúp biết **nó đã hoạt động thế nào** trong phạm vi xem xét.

### 5.2. Một kiểm thử xuyên nguồn

Ví dụ chính sách nêu: mọi yêu cầu xóa được chấp thuận phải được xử lý tại nguồn, read model và kho phân tích theo phạm vi được quyết định.

Auditor có thể:

- Chọn các **yêu cầu giả hoặc mẫu được phê duyệt** đã đánh dấu hoàn tất.
- Đối chiếu `requestId` trong bộ điều phối, trạng thái từ từng service và thống kê kho phân tích.
- Kiểm tra một consumer bị lỗi có thực hiện retry hay vẫn nằm trong DLQ.
- Kiểm tra event cũ hoặc backup restore có thể tạo lại dữ liệu đã xử lý hay không.
- So sánh thời điểm “completed” với thời điểm hậu điều kiện thực sự đạt được.

Nếu service A hoàn thành nhưng data warehouse còn bản sao ngoài thời hạn, cần tìm nguyên nhân trước khi đưa ra finding. Không tự động kết luận mọi record có cùng mã ID đều phải xóa: có thể có nghĩa vụ lưu khác hoặc quá trình giảm định danh được quản trị; hãy xét **phạm vi yêu cầu, mục đích và căn cứ**.

### 5.3. SQL minh họa phát hiện dữ liệu quá hạn

Giả sử một bảng lưu event có `expires_at` theo chính sách đã tính sẵn và `retention_exception_id` cho ngoại lệ được duyệt. Trong môi trường có quyền kiểm tra, dùng truy vấn chỉ đếm:

```sql
SELECT
    data_purpose,
    COUNT(*) AS overdue_records
FROM personal_event_store
WHERE expires_at < CURRENT_TIMESTAMP
  AND retained_at IS NOT NULL
  AND retention_exception_id IS NULL
GROUP BY data_purpose
ORDER BY overdue_records DESC;
```

Điều kiện SQL này **chỉ là ví dụ dữ liệu và schema giả**. Để kết luận finding cần:

- Xác minh `expires_at` được tính đúng theo mục đích, sự kiện kết thúc và chính sách có hiệu lực.
- Xác minh đồng hồ, TTL, job dọn và độ trễ cho phép.
- Đảm bảo `retention_exception_id` thật sự có chứng cứ, không phải cờ tự đặt.
- Tránh đọc dữ liệu từng bản ghi nếu số liệu tổng hợp đã đủ chứng minh vấn đề.
- Rà soát ảnh hưởng của các bản sao còn lại và xác định owner.

Với dữ liệu nhạy cảm, người đánh giá không nên tạo thêm bản export toàn bộ bảng để chỉ đếm những dòng quá hạn.

### 5.4. Phát hiện từ kiểm thử quyền theo đối tượng

Ví dụ một nhân viên hỗ trợ có quyền xem hồ sơ đúng ticket nhưng không có quyền mở hồ sơ ngoài nhiệm vụ. Test bằng **hai người dùng giả**:

```http
GET /internal/support/profiles/profile_demo_B
Authorization: Bearer <test-support-token-assigned-only-to-A>
```

Kết quả mong đợi có thể là `403` hoặc `404` theo thiết kế. Nếu API trả `200` và trả hồ sơ B trong môi trường thử, đó là bằng chứng kỹ thuật của lỗi object authorization. Cần đánh giá **các điều kiện ủy quyền thực tế**, mức rủi ro và liệu đường lỗi cũng tồn tại ở môi trường vận hành.

Không chủ động dò dữ liệu người thật ngoài phạm vi cho phép. Các kiểm thử authorization hoặc export nhạy cảm phải dùng fixture và phê duyệt phù hợp.

## 6. Lấy mẫu: đủ đại diện nhưng không kết luận quá mức

Audit hiếm khi có thể kiểm tra mọi bản ghi hoặc mọi sự kiện. **Lấy mẫu** phải đáp ứng mục tiêu, có phương pháp và nói rõ giới hạn.

### 6.1. Các cách chọn mẫu

| Cách chọn | Khi hữu ích | Giới hạn |
|---|---|---|
| **Ngẫu nhiên có kiểm soát** | Ước lượng lỗi phổ biến trong một tập đồng nhất | Có thể bỏ qua tình huống hiếm nhưng tác động lớn |
| **Theo rủi ro** | Tập trung vào dữ liệu nhạy cảm, export lớn, quyền admin | Không đại diện thống kê cho toàn bộ tập |
| **Theo phân tầng** | Chọn theo service, loại dữ liệu, đối tác, khu vực, thời gian | Cần inventory và quy mô mỗi tầng đáng tin |
| **Theo ngoại lệ** | Các request lỗi, retry, giữ dữ liệu quá hạn, tài khoản rời tổ chức | Dễ có tỷ lệ lỗi cao hơn bình thường vì cố tình chọn trường hợp bất thường |
| **Theo chu kỳ** | Quan sát trước/sau thay đổi hệ thống hoặc trong nhiều tháng | Có thể bỏ qua mùa vụ hoặc một thời kỳ vận hành đặc biệt |
| **Kiểm tra toàn bộ bằng truy vấn tổng hợp** | Đếm record quá hạn, hàng thiếu owner, policy thiếu TTL | Chất lượng phụ thuộc schema và dữ liệu nguồn |

Một audit lấy 20 record quá hạn do bộ lọc tìm lỗi không được báo “20/20 record của toàn tổ chức đều vi phạm”. Kết luận phù hợp là **“cả 20 mẫu được chọn theo điều kiện quá hạn đều có vấn đề X; phạm vi tổng thể cần kiểm tra thêm”**.

### 6.2. Những yếu tố phải ghi trong kế hoạch mẫu

- Tập tổng thể (*population*) và thời gian bao phủ.
- Nguồn dữ liệu, tiêu chí đưa vào/loại ra.
- Phương pháp chọn, kích thước mẫu và lý do.
- Ngày giờ lấy mẫu, phiên bản schema/config tại thời điểm đó.
- Ngoại lệ đã biết, mẫu thất bại do thiếu dữ liệu và các giới hạn.
- Khả năng tái thực hiện bằng lệnh hoặc thủ tục có quyền phù hợp.
- Phạm vi **được phép kết luận**: tập được đánh giá, không suy ra mọi hệ thống.

**Đừng chọn mẫu từ danh sách đã được owner “chuẩn bị sẵn” mà không kiểm tra tính đầy đủ của tập nguồn.** Đây là nguồn thiên lệch phổ biến làm các finding thật bị bỏ sót.

## 7. Bảo vệ chứng cứ audit và chuỗi bàn giao

Audit quyền riêng tư không được trở thành **kho dữ liệu cá nhân thứ hai**.

### 7.1. Nguyên tắc evidence minimization

- Ưu tiên **metadata, thống kê, cấu hình và test fixture giả** thay vì bản sao hồ sơ thật.
- Khi cần tham chiếu bản ghi, dùng ID kiểm soát/giả danh, có bảng ánh xạ ở kho giới hạn nếu cần.
- Che thông tin nhạy cảm trong screenshot, log và báo cáo phân phối rộng.
- Không đưa access token, refresh token, cookie phiên, private key, OTP hoặc chi tiết thẻ vào ticket.
- Nếu phải trích dữ liệu thật, áp dụng cấp quyền, mã hóa, TTL, phê duyệt và nhật ký truy cập.
- Cân nhắc việc băm email/ID có thể **vẫn liên kết hoặc đoán lại được**; không mặc nhiên coi hash là dữ liệu ẩn danh.
- Chỉ sử dụng công cụ hoặc dịch vụ bên ngoài đã được phép cho loại dữ liệu đó; không tải file nhạy cảm lên dịch vụ không được duyệt để “phân tích nhanh”.

### 7.2. Chain of custody và tái lập bằng chứng

Đối với finding có ảnh hưởng lớn, nên ghi:

| Trường | Vai trò |
|---|---|
| `evidence_id` | Tham chiếu duy nhất, không chứa PII trong tên |
| Nguồn và người thu thập | Phân biệt dữ liệu hệ thống, lời phỏng vấn và kết quả test |
| Thời gian UTC và mốc cấu hình | Tái hiện điều kiện; tránh đánh giá bằng chính sách đã thay đổi |
| Phương pháp | Lệnh truy vấn, bộ lọc hoặc test case, phiên bản công cụ |
| Phạm vi | Hệ thống, phân tầng, số lượng mẫu, giới hạn |
| Kết quả | Những điều đã thấy, không trộn giả thuyết |
| Vị trí lưu | Kho được kiểm soát quyền, không phải đường link công khai |
| Tính toàn vẹn | Giá trị kiểm tra hoặc ký số khi cần, tránh công khai hash của bí mật miền nhỏ |
| Thời hạn / người truy cập | Quản trị bằng chứng, điều tra và vòng đời xóa |

Một “đường dẫn ảnh chụp trong chat nội bộ” không đủ làm nguồn chứng cứ dài hạn nếu ảnh có thể bị xóa, chỉnh sửa hoặc người không được phép xem.

### 7.3. Không phá chứng cứ vì cố gắng sửa lỗi ngay

Nếu phát hiện một bucket công khai chứa dữ liệu cá nhân, cần kích hoạt **ứng phó sự cố** và khống chế phù hợp, đồng thời bảo toàn những dấu vết tối thiểu cần thiết. Việc vội xóa tất cả log hoặc toàn bộ bản ghi có thể làm mất khả năng xác định phạm vi bị ảnh hưởng. Người quản lý finding phải phối hợp với đội ứng phó và đầu mối privacy thay vì tự thao tác ngoài thẩm quyền.

## 8. Cấu trúc của một finding có chất lượng

Một finding nên trả lời ít nhất **“Yêu cầu gì — Thực tế gì — Bằng chứng nào — Vì sao — Ảnh hưởng gì — Cần sửa ra sao — Ai chịu trách nhiệm?”**

### 8.1. Các trường bắt buộc trong hồ sơ

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| ID và tiêu đề | Tìm kiếm được, không chung chung | `PRIV-AUD-2026-017 — Data warehouse chưa xóa sự kiện quá hạn` |
| Tiêu chí (criteria) | Chính sách/contract/quy tắc có hiệu lực | Lịch lưu đã phê duyệt cho mục đích đo lường |
| Tình trạng (condition) | Thực tế kiểm chứng được | Truy vấn đếm cho thấy bản ghi hết hạn còn tồn tại |
| Bằng chứng (evidence) | Tham chiếu tới test, cấu hình, số liệu | `EVD-017-A` trong kho hạn chế |
| Phạm vi (scope) | Service, dữ liệu, thời gian, người nhận | Kho analytics, bảng X, kỳ audit |
| Rủi ro/tác động (effect) | Tác động có thể xảy ra cho cá nhân | Theo dõi kéo dài, tăng cơ hội bị lộ |
| Nguyên nhân (cause) | Giả thuyết hoặc root cause đã xác minh | Job TTL không xử lý phân vùng mới |
| Mức độ ưu tiên | Quy tắc phân loại và căn cứ | Cao do dữ liệu chi tiết, quy mô lớn, thời gian dài |
| Hành động/owner | Biện pháp, người chịu trách nhiệm, hạn | Data Platform sửa job, Privacy kiểm tra retention |
| Trạng thái và kiểm tra lại | Khi nào có thể đóng | Test hậu điều kiện và đối soát chạy lại |
| Giới hạn hoặc ngoại lệ | Những gì chưa được kiểm hoặc được giữ có căn cứ | Backup và processor ngoài chưa xác nhận |

### 8.2. Viết mô tả finding không mơ hồ

**Mô tả yếu:**

> “Team Data chưa bảo vệ riêng tư tốt. Cần xử lý sớm.”

Không có tiêu chí, bằng chứng, phạm vi, tác động hay điều kiện đóng.

**Mô tả tốt hơn:**

> “Trong cuộc kiểm tra ngày 30/11/2026, truy vấn chỉ đếm tại kho phân tích `events_region_demo` phát hiện 1.240 bản ghi thử thuộc mục đích `product_analytics` có `expires_at` trước thời điểm kiểm tra nhưng vẫn còn trong bảng chính; bộ lọc ngoại lệ không ghi nhận phê duyệt giữ. Chính sách retention của sản phẩm yêu cầu xử lý các bản ghi này khi hết thời hạn. Khả năng sử dụng dữ liệu quá hạn làm tăng thời gian lưu dấu hành vi. Nhóm Data Platform cần xác minh toàn bộ phân vùng liên quan, sửa job retention và chứng minh xóa/giảm định danh theo chính sách; nhóm Privacy kiểm tra các ngoại lệ và phạm vi bên nhận.”

Các số liệu/tên trong ví dụ đều **giả**, không phải phát hiện thực tế của một tổ chức. Cách viết tốt cũng cần **tránh tuyên bố dữ liệu đã bị truy cập trái phép** nếu chỉ chứng minh dữ liệu tồn lưu.

### 8.3. Mẫu YAML hồ sơ finding

```yaml
finding_id: "PRIV-AUD-DEMO-017"
title: "Retention job missed a data partition"
audit_scope: "Product analytics data pipeline"
criterion:
  reference: "RETENTION-POLICY-DEMO-v3"
  requirement: "Purge or transform expired records as approved"
condition:
  observed_on: "2026-11-30"
  description: "Expired event records remain queryable"
  affected_scope: "Example analytics partition"
evidence:
  - reference: "EVD-DEMO-017-A"
    type: "aggregate_query_result"
  - reference: "EVD-DEMO-017-B"
    type: "job_configuration"
risk:
  data_class: "personal_events"
  likelihood: "needs_assessment"
  impact: "potential_extended_tracking"
  priority: "high_pending_review"
cause:
  status: "hypothesis"
  description: "New partition not included in retention job"
owner:
  accountable_team: "Data Platform"
  privacy_reviewer: "Privacy Function"
remediation:
  immediate: "Restrict access to overdue data"
  corrective: "Fix retention job and process affected partitions"
  preventive: "Add partition onboarding test and TTL monitoring"
  evidence_of_completion:
    - "Full-scope reconciliation"
    - "Repeatable retention test"
status: "open"
closure_gate: "Independent retest and owner approval"
```

Mẫu này minh họa cách quản lý cấu trúc, **không phải schema bắt buộc** của công cụ GRC, tiêu chuẩn hay pháp luật. Không lưu raw hồ sơ người dùng trong trường `evidence` hoặc `description`.

## 9. Phân loại mức độ: dựa trên rủi ro đối với con người

Mức độ của finding phải phản ánh **tác động tới quyền và lợi ích của người bị xử lý dữ liệu**, chứ không chỉ nguy cơ phạt hoặc tổn thất uy tín.

### 9.1. Các chiều đánh giá

1. **Độ nhạy dữ liệu:** thông tin tài khoản phổ thông, lịch sử giao dịch, vị trí chi tiết, dữ liệu sức khỏe, sinh trắc hoặc dữ liệu nhạy cảm khác.
2. **Quy mô và thời gian:** số cá nhân có thể ảnh hưởng, lượng chi tiết, thời hạn và tần suất.
3. **Khả năng truy cập/sử dụng sai:** dữ liệu có thực sự mở cho người ngoài, nhân viên nhiều quyền hay chỉ là cấu hình chưa được khai thác?
4. **Hậu quả tiềm tàng:** theo dõi, phân biệt đối xử, thiệt hại tài chính, ảnh hưởng an toàn cá nhân, mất cơ hội và khả năng thực hiện quyền.
5. **Tính đảo ngược:** thông tin đã chia sẻ rộng hoặc quyết định đã gây hậu quả có thể khó khắc phục hơn dữ liệu nội bộ chưa phát tán.
6. **Hiệu quả kiểm soát bù:** mã hóa, phân quyền, hạn chế truy cập, giám sát, phát hiện và xóa.
7. **Rủi ro tái diễn:** lỗi chỉ ở một cấu hình hay là điểm yếu hệ thống xuất hiện ở mọi dịch vụ?
8. **Nghĩa vụ bắt buộc:** yêu cầu pháp luật hoặc hợp đồng cần xử lý theo điều kiện riêng; không để điểm rủi ro nội bộ xóa nghĩa vụ.

### 9.2. Khung ưu tiên minh họa

| Mức | Tình huống có thể tương ứng | Hành động thường cần |
|---|---|---|
| **Critical / Khẩn cấp** | Đang tiết lộ dữ liệu nhạy cảm diện rộng hoặc có bằng chứng truy cập trái phép đang diễn ra | Kích hoạt ứng phó sự cố, khống chế và điều phối khẩn |
| **High / Cao** | Lỗi phân quyền cho phép đọc dữ liệu người khác hoặc dữ liệu nhạy cảm bị lưu/chia sẻ rộng trái tiêu chí | Owner cấp cao, kế hoạch có hạn, kiểm chứng nhanh, có thể áp dụng biện pháp tạm |
| **Medium / Trung bình** | Kiểm soát thiếu nhất quán trong phạm vi hạn chế, chưa có hậu quả trực tiếp được xác minh | Khắc phục có theo dõi và test chống tái diễn |
| **Low / Thấp** | Thiếu tài liệu hoặc cải tiến giới hạn, tác động thấp và kiểm soát thực tế vẫn hiệu quả | Bổ sung chứng cứ/chính sách, xem trong chu kỳ cải tiến |
| **Unrated / Chưa đủ cơ sở** | Thiếu dữ liệu về phạm vi, độ nhạy hoặc khả năng truy cập | Bổ sung bằng chứng và quyết định tạm phù hợp |

**Đây không phải mức độ pháp lý cố định.** Một tổ chức có thể sử dụng thuật ngữ hoặc thang điểm khác; phải công bố rõ định nghĩa, quyền chấp thuận, cách xử lý khi thiếu thông tin và khi cần kích hoạt incident response.

### 9.3. Rủi ro còn lại và mức nghiêm trọng ban đầu

Một finding có thể được đánh giá **rủi ro ban đầu** trước khi áp dụng biện pháp và **rủi ro còn lại** sau khắc phục. Cần lưu chứng cứ cho mỗi đánh giá; tránh tự động hạ mức finding chỉ vì owner tuyên bố “đã có mã hóa”.

Ví dụ, bucket dữ liệu cá nhân từng public nhưng đã đóng quyền:

- **Tình trạng hiện tại** có thể đã được khống chế.
- **Độ nghiêm trọng của sự kiện đã xảy ra** vẫn cần xét theo khoảng thời gian công khai và bằng chứng truy cập.
- **Rủi ro còn lại** phụ thuộc việc đánh giá log, quyền, cấu hình tương tự và khả năng tái diễn.

Không sửa lịch sử severity chỉ để biểu đồ trông đẹp; ghi nhận các mốc thay đổi kèm lý do.

## 10. Tìm nguyên nhân gốc: không dừng ở “nhân viên quên”

Finding thường tồn tại vì **thiết kế, quy trình, kiểm soát và trách nhiệm** bị lệch nhau. Một bản vá triệu chứng không bảo đảm lỗi không tái diễn.

### 10.1. Ví dụ phân tích 5 Whys

**Finding:** kho dữ liệu giữ sự kiện hành vi quá thời hạn.

1. **Vì sao còn dữ liệu?** Job xóa không xử lý một nhóm phân vùng mới.
2. **Vì sao không xử lý phân vùng mới?** Danh sách phân vùng được cấu hình thủ công.
3. **Vì sao cấu hình không được cập nhật?** Quy trình tạo dataset không có bước đăng ký retention.
4. **Vì sao quy trình thiếu bước?** Owner dữ liệu và owner pipeline chưa thống nhất trách nhiệm.
5. **Vì sao không phát hiện sớm?** Không có kiểm soát tự động đếm bản ghi quá hạn và cảnh báo khi job bỏ sót.

**Nguyên nhân hệ thống giả định:** pipeline onboarding thiếu policy-as-code, kiểm tra và phân công owner.

**Hành động tương ứng:** sửa dữ liệu tồn lưu, tự động hóa retention cho phân vùng mới, yêu cầu metadata bắt buộc khi tạo dataset, bổ sung cảnh báo và kiểm thử.

5 Whys không phải phép chứng minh. Cần đối chiếu code, lịch job, thay đổi cấu hình, ticket và giải thích vận hành; đôi khi có **nhiều nguyên nhân song song**, không phải một chuỗi duy nhất.

### 10.2. Phân biệt ba tầng xử lý

| Tầng | Ví dụ | Tác dụng |
|---|---|---|
| **Containment (khống chế)** | Tạm hạn chế người đọc kho dữ liệu quá hạn | Giảm nguy cơ tức thời; không giải quyết nguyên nhân |
| **Correction (sửa tình trạng)** | Xóa/giảm định danh các bản ghi quá hạn đã xác nhận | Xử lý dữ liệu và hậu quả hiện hữu |
| **Corrective/preventive action (khắc phục/phòng ngừa)** | Thay retention pipeline và thêm CI test/monitoring | Giảm khả năng lặp lại ở dữ liệu mới |

Đừng đóng finding chỉ vì đã làm một trong ba tầng. Tùy mức rủi ro, cần đủ biện pháp để giảm rủi ro, sửa vấn đề và chứng minh kiểm soát hoạt động.

## 11. Kế hoạch CAPA: người phụ trách, mốc và bằng chứng

**CAPA** (*Corrective and Preventive Action*) là cách quản lý hành động sửa lỗi và phòng ngừa tái diễn. Với finding quyền riêng tư, CAPA cần nối trực tiếp tới **nguyên nhân và hậu điều kiện có thể kiểm tra**.

### 11.1. Một hành động tốt có gì?

| Thành phần | Câu hỏi |
|---|---|
| Hành động cụ thể | Sẽ sửa cấu hình, API, quyền truy cập, bản sao hay quy trình nào? |
| Chủ sở hữu | Ai chịu trách nhiệm cuối cùng, ai trực tiếp làm, ai xác minh độc lập? |
| Kết quả mong đợi | Sau sửa, trạng thái nào phải đúng và đo thế nào? |
| Phạm vi | Chỉ một service hay toàn bộ nhóm pipeline/data product? |
| Mốc thời gian | Hạn thực hiện theo mức độ/rủi ro và chính sách, có mốc trung gian? |
| Phụ thuộc | Vendor, đội IAM, data platform, legal/privacy, migration? |
| Biện pháp tạm | Giới hạn truy cập hoặc tắt luồng rủi ro trong lúc khắc phục? |
| Bằng chứng | Pull request/config, test, thống kê hậu điều kiện, xác nhận đối tác |
| Thử chống tái diễn | Có test tích hợp, monitoring, runbook hay kiểm tra lại định kỳ không? |
| Kế hoạch rollback | Nếu cập nhật gây hỏng nghiệp vụ, quay lại thế nào mà không mở lại rủi ro? |

**Ví dụ CAPA yếu:** “Sẽ nhắc đội kỹ thuật tuân thủ quyền riêng tư.”

**Ví dụ CAPA tốt:** “Trước mốc được phê duyệt, Data Platform đổi job retention từ danh sách phân vùng tĩnh sang truy vấn metadata được kiểm soát, chạy xử lý bản ghi quá hạn trong phạm vi X, bổ sung kiểm thử tạo phân vùng mới và cảnh báo số record quá hạn; Privacy kiểm tra kết quả lấy mẫu và xác nhận ngoại lệ hợp lệ.”

### 11.2. Nên tránh mục tiêu mơ hồ

Các tiêu chí “đã đào tạo”, “đã cập nhật chính sách”, “đã triển khai” mới chứng minh **hành động đã xảy ra**, không nhất thiết chứng minh **kiểm soát có hiệu quả**. Đầu ra mong đợi cần bao gồm:

- Dữ liệu quá hạn không còn truy vấn ngoài phạm vi hợp lệ.
- API không còn trả hồ sơ chéo tenant.
- Cookie/SDK tùy chọn không gửi sự kiện trước điều kiện được phép.
- Yêu cầu xóa được xử lý ở các service bắt buộc, có trạng thái partial minh bạch.
- Quy tắc phân quyền hoặc retention được kiểm tra định kỳ với báo cáo lỗi.

## 12. Vòng đời finding từ mở đến đóng

```mermaid
flowchart TD
    A["Phát hiện quan sát"] --> B["Kiểm tra tiêu chí và bằng chứng"]
    B --> C{"Đủ bằng chứng cho finding?"}
    C -- "Chưa" --> D["Bổ sung chứng cứ hoặc ghi observation"]
    D --> B
    C -- "Có" --> E["Đăng ký finding, scope, severity"]
    E --> F{"Có rủi ro đang diễn ra / sự cố?"}
    F -- "Có" --> G["Ứng phó/khống chế theo quy trình"]
    F -- "Không" --> H["Giao owner và phân tích nguyên nhân"]
    G --> H
    H --> I["CAPA: biện pháp tạm, sửa và phòng ngừa"]
    I --> J["Owner nộp bằng chứng khắc phục"]
    J --> K["Auditor/đơn vị xác minh retest độc lập"]
    K --> L{"Hậu điều kiện và phạm vi đạt?"}
    L -- "Không" --> M["Mở lại / sửa CAPA / nâng cấp xử lý"]
    M --> I
    L -- "Có" --> N["Phê duyệt đóng, lưu bằng chứng, theo dõi tái diễn"]
    N --> O["Đóng finding; đưa vào kiểm soát liên tục"]
```

Đây là luồng minh họa. Một tổ chức có thể tách `open`, `validated`, `in_progress`, `ready_for_retest`, `verified`, `closed`, `reopened`, `risk_accepted`. **Cần định nghĩa từng trạng thái**, để báo cáo không nhầm “đã lập kế hoạch” thành “đã giảm rủi ro”.

### 12.1. Các cổng chuyển trạng thái

| Chuyển trạng thái | Điều kiện tối thiểu |
|---|---|
| Quan sát → Finding | Có tiêu chí, tình trạng, bằng chứng và người xác minh |
| Finding → Assigned | Mức ưu tiên tạm, scope và owner xác định |
| Assigned → Remediation in progress | Có kế hoạch/hạn, biện pháp khống chế khi cần |
| In progress → Ready for retest | Owner cung cấp bằng chứng và xác nhận phạm vi đã thực hiện |
| Ready for retest → Verified | Bên kiểm tra xác nhận hậu điều kiện, không chỉ đọc mô tả PR |
| Verified → Closed | Người có thẩm quyền chấp thuận, không còn vấn đề chưa xử lý trong phạm vi |
| Retest failed → Reopened | Nêu phần không đạt, yêu cầu kế hoạch sửa và thời hạn mới |
| Bất kỳ trạng thái → Escalated | Quá hạn, tăng mức tác động, thất bại lặp, sự cố hoặc không có owner |

**Mốc đóng phải có ý nghĩa:** một finding còn rủi ro lớn chưa được xử lý không nên bị “closed” bằng cách đổi tên thành observation.

## 13. Kiểm tra lại và xác nhận đóng finding

Audit kết thúc khi có thể trả lời: **“Biện pháp đã xử lý đúng tình trạng và nguyên nhân trong phạm vi được xác định chưa?”**

### 13.1. Kế hoạch retest nên bắt đầu từ khi viết finding

Với mỗi finding, cần xác định:

- **Hậu điều kiện** có thể quan sát, ví dụ số bản ghi quá hạn ngoài ngoại lệ bằng 0 trong kỳ kiểm tra.
- **Nguồn kiểm chứng:** API, DB, policy engine, job, broker, cache, công cụ vendor.
- **Tập kiểm tra:** không chỉ mẫu lỗi ban đầu mà cả các nhánh/sản phẩm tương tự và dữ liệu mới.
- **Trạng thái trước/sau:** phiên bản cấu hình, ngày thay đổi, test run và mốc dữ liệu.
- **Tính bền vững:** cơ chế nào ngăn tái diễn hoặc phát hiện khi lỗi trở lại.
- **Người xác minh:** người khác với người triển khai biện pháp nếu quy trình/nguồn lực cho phép.

### 13.2. Ví dụ retest với quyền API

**Finding:** một API cho phép tài khoản tenant A đọc hồ sơ tenant B.

Kiểm tra lại:

1. Bảo đảm test vẫn dùng cùng lớp authorization có lỗi trước đây.
2. Dùng tài khoản A và B giả có quyền khác nhau, bao gồm quyền support và ngoại lệ nếu có.
3. Gửi request truy cập hồ sơ B bằng credential A; kết quả phải bị từ chối.
4. Kiểm tra request hợp lệ A → hồ sơ A vẫn hoạt động.
5. Kiểm tra các endpoint tương tự, phương thức export/batch và cache.
6. Xác minh quyền ở service backend chứ không chỉ trên UI/gateway.
7. Kiểm tra log không lộ nội dung B khi trả lỗi.
8. Kiểm tra regression test có trong pipeline và owner bảo trì.

Không nên kết luận đã khắc phục chỉ vì thêm một `if` tại controller nếu một endpoint khác vẫn dùng repository trả full profile.

### 13.3. Ví dụ retest retention với SQL

Trong môi trường thử hoặc kho audit có quyền, so sánh số liệu trước/sau:

```sql
SELECT
    COUNT(*) AS overdue_without_exception
FROM personal_event_store
WHERE expires_at < CURRENT_TIMESTAMP
  AND retained_at IS NOT NULL
  AND retention_exception_id IS NULL;
```

Nếu kết quả bằng 0, đây là **bằng chứng có ích nhưng chưa đủ cho mọi nơi**. Cần kiểm tra:

- Phân vùng và nguồn nào thuộc phạm vi, dữ liệu có nằm ở archive/backup không?
- Job có xử lý **dữ liệu mới phát sinh** và partition mới không?
- Những bản copy downstream còn lưu dữ liệu không?
- `expires_at` và exception được tính đúng không?
- Có thể khôi phục dữ liệu đã xóa từ replay hoặc backup sai cách không?

**Không ép mọi dữ liệu bằng 0** nếu có ngoại lệ lưu giữ hợp lệ; báo cáo phải phân loại phần giữ theo căn cứ và giới hạn sử dụng.

### 13.4. Khi nào đóng, khi nào mở lại?

| Kết quả retest | Hướng xử lý |
|---|---|
| Hậu điều kiện PASS, phạm vi đầy đủ, biện pháp chống tái diễn đã xác minh | Đề xuất đóng với bằng chứng |
| Bản vá chạy nhưng vẫn còn dữ liệu hoặc service ngoài phạm vi | Chưa đóng; bổ sung CAPA |
| Hệ thống đã giảm rủi ro nhưng chưa giải quyết nguyên nhân | Có thể ghi tiến độ/biện pháp tạm, không đồng nghĩa đã khắc phục xong |
| Không thể test vì thiếu quyền hoặc log | Ghi hạn chế và bổ sung cơ chế bằng chứng, không tự coi PASS |
| Vấn đề tái xuất hiện sau đóng | Mở lại hoặc lập finding liên kết tùy chính sách; điều tra nguyên nhân quản trị |
| Rủi ro được chấp thuận theo quy trình ngoại lệ | Ghi quyền chấp thuận, thời hạn và nghĩa vụ; không đổi tên thành “đã sửa” |

## 14. Risk acceptance, ngoại lệ và điều không được “chấp thuận cho qua”

Một số finding không thể khắc phục ngay do phụ thuộc nhà cung cấp, vòng đời hạ tầng hoặc thay đổi nghiệp vụ. Tổ chức có thể có **quy trình chấp nhận rủi ro có thẩm quyền**, nhưng:

- **Không thể dùng risk acceptance để xóa một nghĩa vụ pháp lý bắt buộc** hoặc hợp thức hóa hoạt động trái pháp luật.
- Cần mô tả rủi ro còn lại đối với **cá nhân**, không chỉ chi phí doanh nghiệp.
- Phải xác định ai có thẩm quyền, dựa trên chính sách nào, mức rủi ro nào có thể chấp thuận.
- Có **thời hạn hết hiệu lực**, kiểm soát bù, owner và mốc rà soát.
- Khi hoàn cảnh thay đổi hoặc có sự cố, cần đánh giá lại.
- Báo cáo rõ “rủi ro được chấp thuận” khác với “finding đã được sửa”.

Ví dụ: đối tác chưa hỗ trợ API xóa tự động. Một ngoại lệ có thể quy định **quy trình xóa thủ công có xác nhận**, thời hạn và giám sát cho tới khi tích hợp tự động; việc này **không thay thế** nghĩa vụ xóa/hạn chế xử lý phải thực hiện theo yêu cầu áp dụng.

### 14.1. Quá hạn và escalation

Finding nên được theo dõi theo **mức ưu tiên, tác động, hạn và tiến độ thực tế**. Một quy trình escalation có thể:

1. Nhắc owner trước hạn theo chính sách.
2. Khi quá hạn, yêu cầu nguyên nhân, phương án tạm và ngày sửa mới có căn cứ.
3. Nếu kéo dài hoặc rủi ro tăng, đưa tới chủ nghiệp vụ và đầu mối security/privacy.
4. Nếu có dấu hiệu lộ dữ liệu đang diễn ra, kích hoạt quy trình sự cố.
5. Nếu liên quan nghĩa vụ pháp lý hoặc hợp đồng, tham vấn người có thẩm quyền để quyết định bước tiếp.
6. Ghi mọi quyết định gia hạn hoặc chấp thuận rủi ro cùng bằng chứng.

**Không đặt SLA pháp lý phổ quát** từ ví dụ: mốc khắc phục nội bộ do tổ chức xác định dựa trên rủi ro, còn thời hạn theo luật/hợp đồng phụ thuộc từng nghĩa vụ và bối cảnh.

## 15. Quản lý finding trùng lặp và ảnh hưởng hệ thống

Một lỗi có thể xuất hiện ở nhiều nhóm:

- Cookie analytics kích hoạt sớm ở 5 ứng dụng dùng cùng SDK loader.
- Log chứa token ở 3 microservice do chung middleware.
- Data lake tồn lưu quá hạn ở 20 dataset do cùng template thiếu retention.
- API export lộ dữ liệu khác tenant ở nhiều endpoint do một thư viện phân quyền sai.

Nếu mỗi trường hợp là một finding không liên kết, owner dễ sửa từng chỗ mà **không khắc phục nguyên nhân chung**. Nếu gộp tất cả làm một finding duy nhất, lại dễ che khuất phạm vi và người chịu trách nhiệm.

### 15.1. Cách quản lý parent/child findings

- **Parent/systemic finding:** nêu nguyên nhân chung, phạm vi đã xác minh và chương trình CAPA áp dụng toàn hệ thống.
- **Child finding:** nêu tình trạng cụ thể tại service/sản phẩm, dữ liệu, owner và bằng chứng cần kiểm lại.
- **Linked incident:** nếu sự cố thực tế được kích hoạt, liên kết hồ sơ nhưng không gộp tài liệu sự cố vào kho audit công khai.
- **Regression record:** nếu vấn đề tái diễn sau đóng, liên kết finding cũ để thấy hiệu quả kiểm soát phòng ngừa.

Khi gộp, cần giữ **mỗi hậu điều kiện phải được kiểm tra**. Đóng parent không có nghĩa mọi child đã xử lý xong nếu còn hệ thống chưa retest.

## 16. Theo dõi chỉ số để điều hành và cải tiến

Chỉ số giúp thấy **hệ thống kiểm soát đang khỏe hay yếu**, không nên chỉ thưởng cho “số finding đóng nhiều”.

| Chỉ số | Cách hiểu | Rủi ro khi lạm dụng |
|---|---|---|
| Tổng finding theo trạng thái và mức ưu tiên | Danh mục vấn đề cần quản trị | Số lượng không phản ánh đầy đủ mức tác động |
| Finding quá hạn theo rủi ro | Phát hiện backlog nghiêm trọng | Nếu sửa hạn liên tục, chỉ số mất ý nghĩa |
| Thời gian phát hiện → triage | Khả năng phản ứng ban đầu | Càng nhanh không đồng nghĩa kết luận đúng |
| Thời gian xác minh → khắc phục → đóng | Tốc độ và hiệu quả CAPA | Có thể tạo động cơ đóng sớm khi chưa retest |
| Tỷ lệ retest thất bại | Chất lượng sửa lỗi và tiêu chí chấp nhận | Cần phân tích loại lỗi, tránh phạt người báo trung thực |
| Tỷ lệ reopened | Mức độ bền vững của biện pháp | Phải phân biệt lỗi tái diễn và thay đổi phạm vi |
| Finding lặp theo root cause | Điểm yếu hệ thống cần đầu tư | Không nên chỉ đếm service mà bỏ quy mô |
| Tỷ lệ bằng chứng đủ / thiếu | Chất lượng audit và khả năng kiểm chứng | Có thể tăng giấy tờ nhưng không tăng an toàn |
| Tỷ lệ data product có retention/owner | Mức bao phủ kiểm soát nền | Có owner trên giấy không đảm bảo job hoạt động |
| Thời gian xử lý yêu cầu quyền bị lỗi | Trải nghiệm và rủi ro đối với chủ thể | Không tự thay các thời hạn pháp lý |
| Số ngoại lệ hết hạn nhưng chưa rà soát | Nguy cơ rủi ro được chấp nhận vô thời hạn | Cần xét cả ngoại lệ có tác động thật |

### 16.1. Truy vấn thống kê finding quá hạn

Ví dụ schema giả: bảng `privacy_findings` chứa mức ưu tiên, owner, hạn và trạng thái. Truy vấn **không cần lấy nội dung bằng chứng**:

```sql
SELECT
    severity,
    COUNT(*) AS overdue_findings
FROM privacy_findings
WHERE due_at < CURRENT_TIMESTAMP
  AND status NOT IN ('closed', 'cancelled')
GROUP BY severity
ORDER BY severity;
```

Điều kiện phải phù hợp mô hình trạng thái thật. Ví dụ một finding ở trạng thái `risk_accepted` vẫn có thể cần theo dõi tới ngày hết hiệu lực; không nên loại khỏi báo cáo chỉ vì không còn giao việc ngay. Cũng cần phân biệt **ngày đến hạn gốc** và các **lần gia hạn** để không che giấu lịch sử trễ.

### 16.2. Mẫu dashboard nên thể hiện gì?

Một dashboard hữu ích có thể gồm:

- Số finding **critical/high** đang mở, owner và hạn xử lý.
- Nhóm nguyên nhân phổ biến (phân quyền, retention, vendor, dữ liệu thừa, quyền chủ thể).
- Finding quá hạn và rủi ro còn lại cần escalations.
- Những finding có CAPA đã làm nhưng **chưa retest**.
- Finding mở lại và sự cố liên kết.
- Điểm mù audit: hệ thống chưa có inventory, log hoặc quyền xác minh.
- Các vấn đề được phát hiện sớm trong thiết kế, trước khi dữ liệu thật bị xử lý.

Không đưa tên chủ thể dữ liệu, URL export nhạy cảm hoặc toàn bộ log vào dashboard gửi rộng. Số liệu theo nhóm nhỏ cũng có thể suy ra người cụ thể; áp dụng giảm chi tiết và quyền truy cập phù hợp.

## 17. Phân định vai trò và tính độc lập của kiểm tra

| Vai trò | Trách nhiệm chính |
|---|---|
| Chủ sản phẩm / mục đích dữ liệu | Xác định mục đích, rủi ro nghiệp vụ, tài nguyên và quyết định thay đổi |
| Owner kỹ thuật / chủ hệ thống | Xử lý lỗi trong API, DB, pipeline, IAM, cache, log hoặc SDK |
| Data steward / chủ dữ liệu | Đối chiếu inventory, phân loại, retention, nguồn/bản sao và tính đúng |
| Privacy/DPO hoặc đầu mối tương đương | Hướng dẫn quyền riêng tư, nghĩa vụ, tác động tới cá nhân, DPIA và ngoại lệ |
| Security / incident response | Xác định nguy cơ kỹ thuật, khống chế, bảo toàn chứng cứ và điều tra khi cần |
| Compliance / pháp lý | Kiểm tra quy định, hợp đồng, thông báo và điều kiện chấp thuận rủi ro |
| Auditor / người đánh giá độc lập | Kiểm tra tiêu chí, bằng chứng, mức rủi ro, chất lượng CAPA và retest |
| Ban quản lý có thẩm quyền | Cấp nguồn lực, xử lý mâu thuẫn ưu tiên, xem xét ngoại lệ và escalation |
| Bên xử lý/nhà cung cấp | Cung cấp bằng chứng, khắc phục và xác nhận trong phạm vi hợp đồng |

**Người sửa lỗi không nên là người duy nhất xác nhận lỗi đã biến mất** đối với finding có rủi ro đáng kể. Có thể tổ chức kiểm tra chéo giữa nhóm kỹ thuật với QA, privacy, security hoặc audit, tùy quy mô và mức độc lập được yêu cầu.

### 17.1. Tránh xung đột lợi ích

Auditor cần giữ tính khách quan: tiêu chí áp dụng nhất quán, bằng chứng có thể tái lập, kết luận không bị quyết định bởi áp lực giảm số lượng finding. Nếu người đánh giá đã trực tiếp thiết kế/triển khai kiểm soát đang được audit, tổ chức nên xem xét bố trí người rà soát độc lập hoặc ghi rõ giới hạn.

**Không làm mờ trách nhiệm:** chủ sản phẩm có thể chịu trách nhiệm rủi ro còn lại, nhưng không vì vậy mà đội kỹ thuật không cần sửa lỗi hoặc auditor phải hạ finding theo mong muốn nghiệp vụ.

## 18. Tích hợp finding vào vòng đời phát triển và vận hành

Quy trình audit chỉ hiệu quả lâu dài khi kết luận được chuyển vào **backlog sản phẩm, kiểm thử, vận hành và chính sách**.

### 18.1. Các điểm tích hợp

1. **Design review:** xem xét mục đích, dữ liệu tối thiểu, bên nhận, retention, quyền chủ thể trước khi triển khai.
2. **Pull request / code review:** thêm checklist bảo vệ dữ liệu cho API, event, SDK, log và cache.
3. **CI/CD:** đưa regression test cho finding đã sửa, đặc biệt object authorization và deletion.
4. **Data pipeline onboarding:** yêu cầu metadata purpose/owner/TTL và test phân vùng mới.
5. **Vận hành:** giám sát dữ liệu quá hạn, phiên không thu hồi, export sai quyền và trạng thái yêu cầu quyền chưa xử lý.
6. **Vendor review:** đưa finding vào rà soát nhà cung cấp và đánh giá hiệu quả biện pháp.
7. **DPIA/PIA:** cập nhật rủi ro và biện pháp nếu finding làm thay đổi giả định, quy mô hoặc khả năng đáp ứng quyền.
8. **Management review:** xem xu hướng và những lỗ hổng có tính hệ thống, không chỉ từng ticket.

### 18.2. Từ finding sang regression test

Ví dụ finding “lỗi cache khiến hồ sơ A hiện với B sau logout” có thể tạo test:

```text
Given:
  A và B là hai tài khoản giả trên cùng ứng dụng
  A đã tải thông tin hồ sơ và file nhạy cảm giả
When:
  A đăng xuất
  B đăng nhập
  Một request cũ của A được hoàn tất trễ
Then:
  Không còn hồ sơ, ảnh, file hay ID SDK của A trong phiên B
  Cache B không nhận response từ phiên A
  Log không chứa thông tin nhạy cảm của A
```

Những tình huống đã từng gây finding nên trở thành **bài kiểm tra có thể lặp lại**, không chỉ là ghi chú “cần cẩn thận hơn” cho đội phát triển.

## 19. Tình huống thực hành: audit quản lý dữ liệu marketing

**Bối cảnh:** một công ty thương mại điện tử có hệ thống đặt hàng, analytics và gửi email marketing. Nhóm Privacy yêu cầu đánh giá việc giới hạn mục đích, thực hiện lựa chọn người dùng và xóa dữ liệu khi hết thời hạn.

### 19.1. Khảo sát ban đầu

Đội audit thu thập:

- Danh sách mục đích và các điều kiện sử dụng dữ liệu.
- Sơ đồ luồng từ trang web, ứng dụng, event bus tới analytics và hệ thống gửi email.
- Hợp đồng xử lý với nhà cung cấp và nơi lưu dữ liệu.
- Cấu hình SDK và thử nghiệm với tài khoản giả chưa cho phép analytics tùy chọn.
- Dữ liệu tổng hợp về TTL, số request rút lựa chọn và trạng thái xóa.
- Cơ chế phân quyền và log các bản export.

**Quan sát:** một SDK bên thứ ba gửi mã thiết bị và một số sự kiện thử ngay khi tải trang, trước thời điểm ứng dụng ghi nhận lựa chọn theo chính sách sản phẩm.

### 19.2. Biến quan sát thành finding

**Tiêu chí:** luồng đo lường tùy chọn chỉ được kích hoạt sau khi đáp ứng điều kiện xử lý đã được tổ chức xác định.

**Tình trạng:** trong 8/8 lần thử với cấu hình trình duyệt sạch và tài khoản giả, endpoint analytics nhận sự kiện trước thời điểm xác nhận lựa chọn.

**Bằng chứng:** network trace đã che thông tin, phiên bản build, cấu hình SDK và tài liệu policy; dữ liệu thử không chứa ID thực.

**Rủi ro:** có thể xử lý dữ liệu hành vi ngoài điều kiện áp dụng, khiến người dùng không kiểm soát được hoạt động thu thập theo thông báo. Cần Legal/Privacy xác nhận nghĩa vụ theo phạm vi địa lý và cách xử lý thật.

**Phạm vi chưa xác định:** chưa biết SDK có cùng cấu hình trên ứng dụng di động hoặc những trang khác; cần mở rộng kiểm tra thay vì khẳng định toàn bộ hệ thống vi phạm.

**Ưu tiên:** cao tạm thời nếu có dữ liệu định danh/cá nhân được gửi ở quy mô đáng kể; người có thẩm quyền xác nhận sau khi đánh giá.

### 19.3. CAPA đề xuất

- **Khống chế:** tạm dừng SDK tại các vị trí rủi ro hoặc đổi cấu hình không thu thập trước điều kiện được duyệt.
- **Correction:** xác định các mã dữ liệu đã nhận, người nhận và cách xử lý bản ghi liên quan theo căn cứ/phạm vi thực tế.
- **Khắc phục:** đặt policy gate trước SDK loader; tách purpose analytics và marketing; kiểm soát script và event pipeline.
- **Phòng ngừa:** thêm test chạy trình duyệt sạch, lựa chọn từ chối/đồng ý/rút lại, kiểm tra request mạng và SDK trước khi phát hành.
- **Owner:** Product chịu trách nhiệm luồng lựa chọn, Web Engineering chịu trách nhiệm gate, Vendor Management phối hợp nhà cung cấp, Privacy rà soát điều kiện.
- **Điều kiện đóng:** test trên các nền tảng được liệt kê; không gửi sự kiện tùy chọn trong ngữ cảnh không được phép; đối soát dữ liệu đã thu và ghi kết quả.

### 19.4. Retest

Người xác minh kiểm tra:

1. Trình duyệt/thiết bị sạch, chưa có lựa chọn và đã từ chối.
2. Không có request analytics tùy chọn trước khi điều kiện được đáp ứng.
3. Khi chọn cho phép đúng mục đích, chỉ SDK/sự kiện được duyệt hoạt động.
4. Khi rút lựa chọn, các kênh thu thập liên quan dừng và xử lý bản sao/đối tác theo quy trình.
5. Reload, chuyển tab, phiên khác và một số trình duyệt hỗ trợ không tái kích hoạt SDK sai.
6. Monitoring và regression test được bàn giao; người sở hữu nhận trách nhiệm theo dõi.

**Nếu chỉ sửa giao diện banner nhưng network trace vẫn cho thấy event được gửi**, finding **không đủ điều kiện đóng**.

### 19.5. Một finding thứ hai phát sinh

Trong quá trình mở rộng, đội audit thấy nhà cung cấp phân tích giữ bản ghi chi tiết lâu hơn lịch lưu đã phê duyệt. Đây là **finding riêng hoặc finding liên kết**, vì tiêu chí, nguyên nhân, owner và điều kiện đóng có thể khác với lỗi kích hoạt SDK trước lựa chọn. Không nên gộp hai vấn đề thành “đã sửa banner là xong”.

## 20. Những sai lầm thường gặp

| Sai lầm | Cách làm tốt hơn |
|---|---|
| “Thấy lạ” là lập finding ngay | Xác minh tiêu chí, tình trạng và bằng chứng; có thể ghi observation nếu chưa rõ |
| Chỉ ghi “không tuân thủ GDPR/luật” | Nêu phạm vi, yêu cầu có hiệu lực và kiểm tra với đầu mối có thẩm quyền |
| Đánh giá mức độ theo số bản ghi duy nhất | Xem độ nhạy, hậu quả, khả năng truy cập, đối tượng và thời gian |
| Chụp toàn bộ hồ sơ người thật làm bằng chứng | Dùng fixture giả, số liệu gộp, chứng cứ rút gọn và kho có quyền |
| Chỉ phỏng vấn owner rồi cho PASS | Kết hợp inspection, sampling, reperformance và đối soát thực tế |
| Chọn toàn mẫu lỗi rồi kết luận lỗi toàn hệ thống | Ghi phương pháp lấy mẫu và phạm vi được phép suy luận |
| Giao finding cho “mọi người” | Có accountable owner, người triển khai, người xác minh và hạn |
| Sửa dữ liệu tồn lưu nhưng không sửa pipeline | Khắc phục nguyên nhân, thêm test và theo dõi tái diễn |
| Có PR merged là đánh dấu closed | Yêu cầu retest hậu điều kiện và chứng cứ của môi trường áp dụng |
| Gọi risk accepted là remediated | Ghi riêng ngoại lệ, thẩm quyền, thời hạn, biện pháp bù và rủi ro còn lại |
| Hạ mức độ vì đã khống chế một phần | Giữ lịch sử tác động, phân biệt rủi ro ban đầu và còn lại |
| Cảnh báo sự cố nghiêm trọng nhưng chờ phiên họp audit | Kích hoạt incident response và khống chế theo quy trình |
| Chỉ kiểm tra một service của luồng deletion | Đối soát nguồn, bản sao, index, log, backup và bên xử lý theo phạm vi |
| Xem “không thấy bằng chứng” là “không có vấn đề” | Ghi thiếu telemetry/quyền audit, xử lý điểm mù như giới hạn quan trọng |
| Chạy KPI số finding đóng và phạt người báo lỗi | Theo dõi chất lượng kiểm soát, tỷ lệ tái diễn và rủi ro thực tế |
| Quên xóa chứng cứ audit | Có retention và quyền riêng cho kho bằng chứng, tránh tạo bản sao PII vĩnh viễn |

## 21. Checklist dành cho auditor và owner

- [ ] Mục tiêu, kỳ audit, hệ thống, dữ liệu, người nhận và giới hạn phạm vi đã rõ.
- [ ] Tiêu chí đánh giá có nguồn, phiên bản và người xác nhận; không áp quy định pháp lý không kiểm chứng.
- [ ] Có inventory và sơ đồ luồng dữ liệu bao gồm bản sao, SDK, nhà cung cấp, log và backup.
- [ ] Bằng chứng được thu thập theo nguyên tắc tối thiểu; dữ liệu thật có bảo vệ, owner và TTL phù hợp.
- [ ] Kế hoạch mẫu nêu phương pháp, population, thời gian và giới hạn kết luận.
- [ ] Mọi finding có criteria, condition, evidence, scope, effect và cause/giả thuyết được tách rõ.
- [ ] Mức độ ưu tiên xét tác động tới cá nhân, quy mô, tính nhạy cảm, khả năng truy cập và rủi ro tái diễn.
- [ ] Finding đang diễn ra gây rủi ro cao được chuyển tới quy trình incident response hoặc khống chế khi cần.
- [ ] Có owner chịu trách nhiệm và CAPA gồm containment, correction, corrective/preventive action phù hợp.
- [ ] Có hạn, mốc kiểm tra, phụ thuộc, phương án tạm và cơ chế escalation khi quá hạn.
- [ ] Điều kiện đóng được viết trước khi khắc phục, có hậu điều kiện đo và bằng chứng độc lập.
- [ ] Retest xem các nhánh liên quan, bản sao downstream, sự kiện đến muộn và khả năng tái diễn.
- [ ] Kết quả thử thất bại dẫn đến reopened/escalation, không cố đóng bằng lý do đã triển khai.
- [ ] Ngoại lệ/risk acceptance có thẩm quyền, lý do, thời hạn và không thay nghĩa vụ bắt buộc.
- [ ] Finding trùng hoặc hệ thống được liên kết parent/child nhưng không làm mất phạm vi kiểm tra riêng.
- [ ] Bảng theo dõi không lộ thông tin cá nhân, có quyền truy cập và vòng đời chứng cứ.
- [ ] Các kết luận liên quan DPIA/PIA, quyền chủ thể, mục đích, chia sẻ và retention được cập nhật khi cần.
- [ ] Regression tests và giám sát liên tục đã được tích hợp để ngăn vấn đề tái xuất.

## 22. Tự kiểm tra

**Câu 1.** Auditor nhận thấy một database có 200 bảng và lập finding “không tuân thủ giảm thu thập” chỉ vì số bảng nhiều. Kết luận này đã đủ chưa?

**Gợi ý:** Chưa. Cần tiêu chí, loại dữ liệu, mục đích, phạm vi, thời hạn, người nhận và bằng chứng dữ liệu thừa so với nhu cầu. Số bảng không tự chứng minh thu thập quá mức.

**Câu 2.** Một finding ghi “cần cải thiện bảo mật” nhưng không có bằng chứng hoặc người chịu trách nhiệm. Điều gì phải bổ sung?

**Gợi ý:** Tiêu chí, tình trạng thực tế, evidence có thể kiểm tra, scope, rủi ro với cá nhân, giả thuyết nguyên nhân, owner, CAPA, mốc và điều kiện đóng.

**Câu 3.** Lỗi API trả dữ liệu khác tenant đã được sửa bằng một PR, nhưng auditor chưa retest. Finding có nên đóng?

**Gợi ý:** Không nên. Phải xác minh endpoint/luồng thật, các trường hợp hợp lệ và sai quyền, cache, test regression và bằng chứng bản sửa đã được triển khai.

**Câu 4.** Một bucket chứa dữ liệu cá nhân đang công khai. Có nên chờ kết thúc audit mới thông báo để tránh ảnh hưởng lịch kiểm tra?

**Gợi ý:** Không. Cần kích hoạt ứng phó/khống chế theo quy trình, bảo toàn bằng chứng an toàn và phối hợp privacy/legal khi có khả năng vi phạm dữ liệu cá nhân.

**Câu 5.** Auditor kiểm tra 15 mẫu được chọn vì đã quá hạn lưu và tất cả 15 đều sai. Có thể kết luận 100% dữ liệu của công ty quá hạn không?

**Gợi ý:** Không. Đây là mẫu theo điều kiện lỗi; cần định nghĩa population và phương pháp lấy mẫu trước khi suy rộng. Có thể nêu 15/15 mẫu có vấn đề và đề nghị kiểm tra tổng thể.

**Câu 6.** Owner xóa 10.000 bản ghi quá hạn và muốn đóng finding, nhưng hệ thống vẫn tạo phân vùng không áp dụng TTL. Có nên đóng không?

**Gợi ý:** Chưa. Tình trạng hiện tại đã được sửa một phần nhưng nguyên nhân chưa được khắc phục; cần sửa pipeline, thêm test và chứng minh xử lý dữ liệu mới.

**Câu 7.** Đội nghiệp vụ nói “chấp nhận rủi ro” để không sửa một yêu cầu pháp lý bắt buộc. Kết luận audit thế nào?

**Gợi ý:** Risk acceptance nội bộ không xóa nghĩa vụ theo luật. Cần đầu mối pháp lý/privacy và người có thẩm quyền để xử lý, không đóng finding như đã remediated.

**Câu 8.** Một nhà cung cấp phản hồi “đã xóa” nhưng không có xác nhận phạm vi hoặc bằng chứng theo thỏa thuận. Finding có đủ điều kiện đóng?

**Gợi ý:** Cần xem hợp đồng và mức rủi ro; thông thường phải có xác nhận và kiểm tra phù hợp với phạm vi, không mặc định một email chung là bằng chứng đầy đủ.

**Câu 9.** Một finding đã đóng tái xuất hiện sau ba tháng. Nên làm gì?

**Gợi ý:** Mở lại hoặc tạo finding liên kết theo quy trình, điều tra nguyên nhân hệ thống, xem lại hiệu quả CAPA, mở rộng phạm vi và nâng mức theo rủi ro thực tế.

**Câu 10.** Vì sao audit log và kho bằng chứng phải được quản lý như dữ liệu có khả năng nhận dạng?

**Gợi ý:** Chúng có thể chứa actor, ID hồ sơ, thời gian và ngữ cảnh truy cập, liên kết được về cá nhân. Cần bảo vệ quyền truy cập, mục đích, lưu giữ, tính toàn vẹn và xóa có căn cứ.

### Ghi nhớ cốt lõi

**Phát hiện và quản lý finding** là một chu trình kiểm chứng: **có tiêu chí rõ → quan sát thực tế → thu bằng chứng tối thiểu → xác định rủi ro → giao owner → xử lý nguyên nhân → retest độc lập → đóng hoặc mở lại theo kết quả**. Với quyền riêng tư, finding tốt không chỉ mô tả lỗi kỹ thuật mà cho biết **dữ liệu của ai, dùng để làm gì, ở đâu, trong bao lâu và rủi ro đối với cá nhân là gì**. Việc khắc phục chỉ có ý nghĩa khi **tình trạng đã sửa, nguyên nhân được xử lý và có cơ chế phát hiện tái diễn**, đồng thời bản thân quá trình audit không tạo thêm rủi ro cho dữ liệu cá nhân.
