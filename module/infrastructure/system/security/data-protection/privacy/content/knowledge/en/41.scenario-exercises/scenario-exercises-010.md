# Bảng kiểm trước khi phát hành

## 1. Vì sao cần bảng kiểm quyền riêng tư trước release?

Một tính năng mới sắp phát hành. Đội sản phẩm đã hoàn tất giao diện, kỹ thuật đã qua kiểm thử chức năng, bảo mật đã rà soát lỗ hổng. Tuy nhiên, phiên bản mới bắt đầu gửi sự kiện sử dụng tới nhà cung cấp analytics, lưu thêm lịch sử tìm kiếm và cho nhân viên hỗ trợ xem một số trường hồ sơ khách hàng.

Nếu chỉ kiểm tra ứng dụng có chạy đúng hay không, tổ chức có thể bỏ sót những câu hỏi quan trọng: dữ liệu mới có thật sự cần thiết không, mục đích đã được xác định và thông báo chưa, bên nhận đã được phê duyệt chưa, quyền truy cập có bị mở rộng quá mức không, dữ liệu có thời hạn lưu rõ ràng không, người dùng có thực hiện được lựa chọn và quyền của mình không?

**Bảng kiểm trước khi phát hành (privacy release checklist)** là công cụ rà soát có cấu trúc để xác định một sản phẩm, tính năng, thay đổi kiến trúc hoặc hoạt động xử lý dữ liệu cá nhân đã sẵn sàng đưa vào môi trường thực tế hay chưa. Bảng kiểm chuyển các nguyên tắc bảo vệ quyền riêng tư thành câu hỏi cụ thể, bằng chứng cần xem, người chịu trách nhiệm và điều kiện quyết định phát hành.

Trong module SECURITY_DATA_PROTECTION_PRIVACY, bảng kiểm này gắn với toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu, quyền của chủ thể và đánh giá tác động quyền riêng tư.

**Một mục được đánh dấu hoàn tất phải có bằng chứng phù hợp.** Việc có tài liệu chính sách, một checkbox trong ticket hoặc lời xác nhận “đã kiểm tra” không tự chứng minh hệ thống thực hiện đúng trong môi trường phát hành.

### Mục tiêu học tập

Sau bài này, người học có thể:
1. Xác định phạm vi thay đổi và hoạt động xử lý dữ liệu bị ảnh hưởng trước release.
2. Rà soát mục đích, căn cứ xử lý, loại dữ liệu, nhóm chủ thể, bên nhận và thời hạn lưu.
3. Kiểm tra thiết kế minh bạch, lựa chọn, quyền truy cập và cơ chế thực hiện quyền của chủ thể.
4. Xác minh kiểm soát kỹ thuật, kiểm thử quyền, retention, deletion, logging, vendor và ứng phó sự cố.
5. Phân loại điểm chưa đạt, điều kiện chặn phát hành, ngoại lệ và rủi ro còn lại.
6. Lập quyết định go/no-go có người phê duyệt, bằng chứng và kế hoạch theo dõi sau phát hành.

## 2. Phạm vi áp dụng và thời điểm sử dụng

Bảng kiểm phù hợp cho:
- Phát hành sản phẩm hoặc tính năng mới có xử lý dữ liệu cá nhân.
- Thêm trường dữ liệu, sự kiện analytics, SDK, cookie hoặc tracker.
- Thay đổi mục đích, căn cứ xử lý, thông báo hoặc lựa chọn của người dùng.
- Mở API, GraphQL, webhook, export hoặc quyền truy cập mới.
- Thêm nhà cung cấp, bên xử lý phụ, vùng lưu trữ hoặc tích hợp AI.
- Thay đổi thời hạn lưu, backup, xóa hoặc luồng thực hiện quyền.
- Thay đổi mô hình phân quyền, tenant, tìm kiếm, logging hoặc kiến trúc dữ liệu.
- Phát hành model, profiling, chấm điểm hoặc quyết định tự động.
- Di chuyển dữ liệu, hợp nhất hệ thống hoặc kết thúc dịch vụ.

Không phải mọi bản sửa giao diện nhỏ đều cần chạy toàn bộ bảng kiểm như một dự án lớn. Tuy nhiên, quy trình thay đổi phải có bước screening để xác định thay đổi có tác động tới dữ liệu, mục đích, chủ thể, bên nhận, quyền hoặc rủi ro hay không. Một thay đổi code nhỏ có thể tạo tác động lớn nếu nó mở thêm trường response hoặc bật SDK mới.

| Thời điểm | Mục tiêu | Đầu ra |
| --- | --- | --- |
| Trước khi chốt thiết kế | Nhận diện thay đổi và ngăn vấn đề từ sớm | Screening, data flow, quyết định review |
| Trước production release | Chứng minh control và điều kiện đã sẵn sàng | Checklist, bằng chứng, kết quả test, sign-off |
| Sau release | Xác minh hành vi thực tế và xử lý thay đổi | Monitoring, issue, review theo trigger |

Bảng kiểm không thay thế PIA/DPIA, legal review, security assessment, kiểm thử chức năng hoặc quy trình quản lý thay đổi. Nó liên kết kết quả của các hoạt động đó vào quyết định phát hành.

## 3. Cách sử dụng và trạng thái kiểm tra

Với từng câu hỏi, ghi trạng thái, bằng chứng, owner và ghi chú/điều kiện.

| Trạng thái | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| PASS | Đạt và có bằng chứng phù hợp với phạm vi | Tiếp tục các gate còn lại |
| FAIL | Không đạt hoặc kiểm thử cho thấy control không hoạt động | Khắc phục và kiểm tra lại |
| BLOCKED | Chưa thể đánh giá do thiếu dữ liệu, quyền, bằng chứng hoặc người xác nhận | Không tự đánh dấu PASS; chỉ định người giải quyết |
| N/A | Không áp dụng với phạm vi cụ thể | Ghi căn cứ và người duyệt |
| CONDITIONAL | Chỉ đạt khi điều kiện được hoàn thành hoặc giới hạn được thực thi | Ghi điều kiện, owner, hạn và cách kiểm chứng |
| NOT STARTED | Chưa thực hiện | Lập công việc và đánh giá tác động tới lịch phát hành |

Nên tách trạng thái triển khai:
- **Planned:** mới có kế hoạch hoặc ticket.
- **Implemented:** đã triển khai.
- **Verified:** đã kiểm tra trên cấu hình/môi trường phù hợp.
- **Monitored:** đã có cơ chế theo dõi vận hành.

Cấu hình có trong code nhưng chưa bật ở production không phải control đã được xác minh. Ticket đã tạo không phải bằng chứng vấn đề đã khắc phục.

### Mẫu một dòng checklist

| Check ID | Câu hỏi | Trạng thái | Bằng chứng | Owner | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| PRIV-01 | Mục đích và phạm vi dữ liệu đã được phê duyệt? | PASS | Processing record v3, decision PR-18 | Product owner | Scope phiên bản |
| PRIV-02 | Event mới chỉ gửi trường đã duyệt? | BLOCKED | Chưa có network capture | Analytics owner | Chưa bật tracking |
| PRIV-03 | TTL đã chạy đúng trong môi trường thử? | FAIL | Expiry test vẫn đọc được bản ghi | Data platform | Chặn luồng liên quan |

Các dòng chỉ là ví dụ minh họa, không phải kết quả kiểm tra một hệ thống thật.

## 4. Bước 0 — Xác định thay đổi và phạm vi release

Trước khi rà soát chi tiết, phải biết chính xác thứ gì sắp đưa vào production.

### Checklist phạm vi

- [ ] Có tên release, phiên bản/build, ngày dự kiến và môi trường đích.
- [ ] Có mô tả thay đổi chức năng và kỹ thuật liên quan.
- [ ] Xác định service, API, database, SDK, queue, storage và vendor bị ảnh hưởng.
- [ ] Liệt kê nhóm chủ thể: khách hàng, nhân viên, người dùng ứng dụng, người đại diện hoặc bên thứ ba.
- [ ] Xác định hoạt động xử lý mới, thay đổi hoặc kết thúc.
- [ ] So sánh luồng dữ liệu trước và sau thay đổi.
- [ ] Xác định quốc gia/khu vực cung cấp dịch vụ, lưu trữ và truy cập hỗ trợ khi liên quan.
- [ ] Chỉ rõ phần ngoài phạm vi và lý do.
- [ ] Xác định owner chịu trách nhiệm trả lời câu hỏi chưa rõ.
- [ ] Kiểm tra thay đổi có ảnh hưởng PIA/DPIA, hợp đồng, thông báo hoặc quyền chủ thể hiện có không.

### Ví dụ: thay analytics SDK

Trước release, ứng dụng chỉ gửi event tới hệ thống nội bộ. Phiên bản mới thêm SDK bên thứ ba và gửi ID thiết bị, màn hình đã xem và thời điểm sự kiện.

Phạm vi cần gồm mã SDK và cấu hình client, event do ứng dụng phát, metadata tự thu thập bởi SDK, gateway/backend nếu có server-side forwarding, vendor/subprocessor/nơi xử lý/log, cơ chế lựa chọn theo mục đích khi áp dụng và luồng yêu cầu truy cập/xóa.

Chỉ đánh giá file cấu hình SDK mà không kiểm tra request thực sẽ bỏ sót metadata tự động hoặc đường gửi khác.

### Bằng chứng cần có

Release note, ticket thay đổi, architecture/data flow, danh sách service/API/schema, danh sách vendor, processing activity record, danh sách nhóm chủ thể và quyết định screening. Tài liệu cần đúng phiên bản sắp phát hành.

## 5. Bước 1 — Mục đích, căn cứ xử lý và giới hạn sử dụng

Mỗi hoạt động xử lý cần có mục đích cụ thể. “Cải thiện trải nghiệm” hoặc “phục vụ analytics” có thể quá chung nếu không giải thích dữ liệu nào được dùng và kết quả cần đạt là gì.

### Checklist mục đích

- [ ] Mỗi hoạt động xử lý có mục đích rõ, cụ thể và được owner xác nhận.
- [ ] Mục đích mới được phân biệt với mục đích đã có.
- [ ] Đã xác định loại dữ liệu và nhóm chủ thể cho từng mục đích.
- [ ] Đã xác định vai trò của tổ chức, nhà cung cấp và bên nhận theo hoạt động.
- [ ] Căn cứ xử lý được xác định theo luật áp dụng và hoàn cảnh thực tế.
- [ ] Khi dựa vào đồng ý, cơ chế đồng ý phù hợp, có thông tin, có thể chứng minh và có thể rút lại theo nghĩa vụ áp dụng.
- [ ] Không lấy một lựa chọn chung để gộp các mục đích khác nhau.
- [ ] Mục đích thứ cấp, profiling, AI training hoặc quảng cáo được đánh giá riêng khi có.
- [ ] Đã xem tính cần thiết và phương án ít xâm nhập hơn.
- [ ] Giới hạn mục đích được phản ánh vào policy, API, event, vendor và quyền truy cập.
- [ ] Có cơ chế phát hiện khi code hoặc bên nhận dùng dữ liệu ngoài mục đích đã duyệt.

### Câu hỏi cần trả lời

1. Chức năng này cần dữ liệu để đạt kết quả nào?
2. Nếu bỏ trường dữ liệu này, chức năng có còn đạt mục tiêu không?
3. Dữ liệu có được dùng cho mục đích mới sau khi đã thu thập không?
4. Có hệ thống hoặc bên nhận nào tự sử dụng dữ liệu cho mục đích riêng không?
5. Lựa chọn của cá nhân có thực sự ngăn luồng xử lý liên quan không?
6. Có ngoại lệ lưu giữ hoặc nghĩa vụ pháp lý cần xem xét không?

### Bằng chứng

Processing activity/ROPA hoặc hồ sơ tương đương, purpose registry, legal/privacy review, quyết định của data owner, mô tả chức năng, policy config và test chứng minh mục đích được thực thi.

**Gate:** Không phát hành hoạt động xử lý khi mục đích hoặc căn cứ bắt buộc chưa được xác định, hoặc thiết kế đang thực hiện mục đích chưa được phê duyệt.

## 6. Bước 2 — Dữ liệu, nguồn và tối thiểu hóa

Bảng kiểm phải nhìn vào dữ liệu thực tế, không chỉ tên trường trong tài liệu thiết kế.

### Checklist kiểm kê dữ liệu

- [ ] Có danh sách trường được thu thập, tạo ra, suy luận, nhận từ bên ngoài và gửi đi.
- [ ] Đã phân loại dữ liệu cá nhân, dữ liệu nhạy cảm, định danh, giả danh và tổng hợp.
- [ ] Đã xác định nguồn dữ liệu và phương pháp thu thập.
- [ ] Đã xem dữ liệu tự do, URL, header, metadata, attachment, ảnh, crash report và log.
- [ ] Đã xác định trường không cần và loại khỏi schema/payload.
- [ ] Đã xem có thể tổng hợp, giảm độ chính xác, token hóa hoặc giả danh hóa không.
- [ ] Đã đánh giá khả năng liên kết/tái nhận diện khi kết hợp nguồn khác.
- [ ] Dữ liệu thử nghiệm không dùng bản sao dữ liệu thật nếu không có căn cứ và kiểm soát phù hợp.
- [ ] Dataset/event/schema có version và owner.
- [ ] Dữ liệu nhạy cảm không tự động đi vào analytics, log, support hoặc AI service.
- [ ] Thay đổi trường dữ liệu được review trước phát hành.

### Ví dụ: API hồ sơ khách hàng

Mục tiêu màn hình chỉ cần hiển thị tên và trạng thái đơn. Backend hiện trả toàn bộ hồ sơ gồm địa chỉ, số điện thoại, lịch sử thanh toán và ghi chú nội bộ.

Kiểm soát cần có DTO riêng, allowlist trường, kiểm tra quyền object/field, test response thực tế và rà soát log/cache/export. Ẩn trường ở frontend không phải data minimization nếu dữ liệu vẫn nằm trong response network.

### Checklist tối thiểu hóa theo kênh

| Kênh | Điều cần xác minh |
| --- | --- |
| Web/mobile | Chỉ thu khi cần; không chạy SDK/permission ngoài điều kiện |
| API response | Không trả trường thừa; kiểm tra nested object |
| Database | Không lưu thêm bản sao nếu không có mục đích |
| Event/analytics | Schema hẹp; không gửi định danh hoặc nội dung không cần |
| Logging/tracing | Redaction ở nguồn; không ghi token/request body nhạy cảm |
| Export/report | Trường và phạm vi theo người yêu cầu; có expiry |
| AI prompt/RAG | Chỉ gửi context cần thiết; kiểm soát log, output và bên nhận |
| Vendor | Chỉ chia sẻ dữ liệu được duyệt theo hợp đồng và mục đích |

### Bằng chứng

Data inventory, schema diff, data flow, sample payload đã khử dữ liệu, test response/event, kết quả scan PII có phạm vi và phê duyệt của data owner.

**Gate:** Dừng luồng phát hành nếu có trường nhạy cảm hoặc dữ liệu của người khác được gửi ngoài phạm vi, hoặc không xác định được nguồn/quyền của dữ liệu cần thiết.

## 7. Bước 3 — Minh bạch, thông báo và lựa chọn

Một tính năng có thể có căn cứ xử lý nhưng vẫn chưa đáp ứng yêu cầu minh bạch. Thông báo phải phản ánh hoạt động thực tế và lựa chọn phải được thực thi ở nơi dữ liệu được xử lý.

### Checklist thông báo

- [ ] Thông báo quyền riêng tư mô tả đúng loại dữ liệu và mục đích.
- [ ] Nhóm bên nhận/nhà cung cấp và hoạt động chia sẻ được cập nhật khi cần.
- [ ] Thông tin về thời hạn hoặc tiêu chí lưu giữ phù hợp.
- [ ] Kênh liên hệ và cách thực hiện quyền được cập nhật.
- [ ] Thông báo phù hợp ngữ cảnh, ngôn ngữ và thời điểm thu thập.
- [ ] Không dùng câu chung gây hiểu nhầm về dữ liệu, theo dõi hoặc AI.
- [ ] Thông báo có version, ngày hiệu lực và người review.
- [ ] Thay đổi trọng yếu được truyền đạt theo cách và thời điểm phù hợp với nghĩa vụ áp dụng.

### Checklist lựa chọn/đồng ý khi áp dụng

- [ ] Mỗi mục đích cần lựa chọn có lựa chọn tách biệt, rõ ràng.
- [ ] Không chọn sẵn hoặc gây sức ép không phù hợp.
- [ ] Từ chối mục đích không cần thiết không làm mất chức năng cốt lõi khi điều kiện đó không phù hợp.
- [ ] Có thể thay đổi hoặc rút lại lựa chọn bằng kênh dễ tiếp cận.
- [ ] Trạng thái lựa chọn được ghi nhận với phiên bản, mục đích và thời điểm cần thiết.
- [ ] Backend, SDK, job và vendor thực thi lựa chọn.
- [ ] Kiểm tra server-side không tiếp tục gửi sau khi lựa chọn thay đổi.
- [ ] Có quy trình xử lý dữ liệu đã thu thập theo căn cứ và nghĩa vụ áp dụng.

Không phải mọi hoạt động xử lý đều dựa trên đồng ý. Không dùng một nút “đồng ý tất cả” để thay thế việc xác định căn cứ phù hợp.

### Bằng chứng

Privacy notice version, ảnh/chụp màn hình đã khử dữ liệu, content review, preference schema, test trước/sau khi thay đổi lựa chọn và network trace được bảo vệ.

**Gate:** Không phát hành luồng thu thập hoặc theo dõi khi cần thông báo/lựa chọn mà chưa có, hoặc khi lựa chọn không được thực thi ở hệ thống thực.

## 8. Bước 4 — Quyền truy cập và bảo vệ dữ liệu

Đăng nhập thành công không có nghĩa người dùng được xem mọi bản ghi hoặc trường.

### Checklist phân quyền

- [ ] Có ma trận subject–action–resource–context được phê duyệt.
- [ ] Kiểm soát truy cập chạy ở server/service/data layer đáng tin cậy.
- [ ] Owner, tenant và quan hệ công việc được kiểm tra trước khi trả dữ liệu.
- [ ] Có kiểm soát theo trường đối với dữ liệu nhạy cảm.
- [ ] Quyền admin, support, export và unmask được tách rõ.
- [ ] Service account có scope tối thiểu theo nhiệm vụ.
- [ ] Token, secret và khóa mã hóa được quản lý an toàn.
- [ ] Quyền hết hạn/thu hồi không còn hiệu lực vượt giới hạn đã duyệt.
- [ ] Cache, search, storage, GraphQL, queue, export và mobile offline không mở đường vượt quyền.
- [ ] Quyền nhân viên và vendor được review phù hợp.
- [ ] Audit log ghi metadata cần thiết mà không tạo thêm lộ lọt dữ liệu.
- [ ] Đã kiểm tra quyền đọc, sửa, xóa, tìm kiếm và xuất dữ liệu.

### Checklist bảo vệ kỹ thuật

- [ ] Mã hóa khi truyền và khi lưu phù hợp rủi ro.
- [ ] Khóa được quản lý, phân quyền và luân chuyển theo chính sách.
- [ ] Môi trường test/staging không mở rộng quyền truy cập dữ liệu production.
- [ ] Log/trace không chứa token, mật khẩu hoặc PII ngoài nhu cầu.
- [ ] Storage không public trái thiết kế.
- [ ] Không có dữ liệu cá nhân trong URL/header không cần thiết.
- [ ] Các điểm tích hợp có xác thực, phân quyền và kiểm soát lưu lượng.
- [ ] Có biện pháp bảo vệ bản export, file tạm và dữ liệu offline.

### Bộ test tối thiểu

| Ca test | Kỳ vọng |
| --- | --- |
| User A đọc bản ghi A | Allow đúng trường |
| User A đọc bản ghi B | Deny, không lộ metadata nhạy cảm |
| Tenant A truy cập bản ghi tenant B | Deny |
| Support đọc field ngoài ticket | Deny hoặc mask theo policy |
| User gọi endpoint admin/export | Deny nếu không có quyền riêng |
| Quyền bị thu hồi | Request mới bị từ chối theo mục tiêu |
| URL/file đã hết hạn | Không tải được ngoài giới hạn |
| Cache dùng chung | Không trả response của người/tenant khác |

### Bằng chứng

IAM/policy config, access review, API contract, integration/e2e test, schema diff, storage policy, signed URL test, audit log và kết quả remediation.

**Gate:** Lỗi truy cập chéo người dùng/tenant, đọc trường nhạy cảm không có quyền, export ngoài phạm vi hoặc secret bị lộ phải được xử lý trước khi phát hành đường dữ liệu bị ảnh hưởng.

## 9. Bước 5 — Chia sẻ dữ liệu, nhà cung cấp và bên xử lý phụ

Bên nhận mới tạo luồng xử lý mới. Bảng kiểm phải bao gồm nhà cung cấp chính, subprocessor và hệ thống hỗ trợ có thể tiếp cận dữ liệu.

### Checklist vendor

- [ ] Nhà cung cấp có trong inventory và có business/technical owner.
- [ ] Dịch vụ/tính năng cụ thể được xác định.
- [ ] Vai trò của các bên theo hoạt động xử lý đã được xem xét.
- [ ] Loại dữ liệu, mục đích, quy mô và thời gian lưu đã rõ.
- [ ] Subprocessor, bên nhận tiếp, nơi lưu và truy cập hỗ trợ được xác minh.
- [ ] Due diligence privacy/security/legal theo mức rủi ro đã hoàn tất.
- [ ] DPA/điều khoản xử lý và nghĩa vụ phù hợp được review khi cần.
- [ ] Không có quyền dùng dữ liệu thứ cấp chưa được phê duyệt.
- [ ] Cơ chế thông báo thay đổi subprocessor/mục đích/địa điểm đã rõ.
- [ ] Vendor hỗ trợ quyền chủ thể và yêu cầu xóa theo phạm vi nghĩa vụ.
- [ ] Nghĩa vụ thông báo và phối hợp sự cố được quy định.
- [ ] Có kế hoạch thu hồi quyền và offboarding.

### Checklist tích hợp kỹ thuật

- [ ] API key/service account có scope tối thiểu.
- [ ] Chỉ gửi trường trong allowlist.
- [ ] Payload đã được kiểm tra thực tế, kể cả metadata do SDK tự thu.
- [ ] Không gửi PII tới endpoint hoặc mục đích chưa phê duyệt.
- [ ] Không có endpoint debug/test gửi dữ liệu thật ra ngoài.
- [ ] Log/retry/dead-letter queue không tạo bản sao ngoài kiểm soát.
- [ ] Có thể dừng hoặc thu hồi luồng gửi khi vendor gặp sự cố hoặc hợp đồng kết thúc.
- [ ] Chứng cứ vùng lưu/chuyển dữ liệu phù hợp hoạt động thực tế.

### Bằng chứng

Vendor review, DPA/contract reference, subprocessor list, data flow, network capture đã khử dữ liệu, token scope, API test, deletion test và quyết định phê duyệt.

**Gate:** Không bật luồng dữ liệu thật tới vendor chưa được phê duyệt hoặc khi thiếu điều kiện bắt buộc về hợp đồng, căn cứ, chuyển dữ liệu hay bảo vệ dữ liệu.

## 10. Bước 6 — Lưu giữ, xóa và backup

Dữ liệu cá nhân phải có mục đích và thời hạn/tiêu chí lưu giữ rõ. Không dùng một thời hạn chung cho mọi loại dữ liệu.

### Checklist retention

- [ ] Mỗi nhóm dữ liệu có owner, mục đích và thời hạn/tiêu chí lưu.
- [ ] Thời hạn có cơ sở và phù hợp nhu cầu/nghĩa vụ áp dụng.
- [ ] TTL/lifecycle/job được cấu hình ở các kho liên quan.
- [ ] Log, export, cache, object storage và vector index được xem xét riêng.
- [ ] Backup có lịch lưu, quyền truy cập và cơ chế restore rõ.
- [ ] Có quy tắc xử lý legal hold hoặc ngoại lệ lưu giữ hợp lệ.
- [ ] Hết thời hạn thì dữ liệu không còn dùng cho mục đích đã kết thúc.
- [ ] Có cảnh báo khi job xóa thất bại hoặc dữ liệu tồn đọng.

### Checklist deletion

- [ ] Có data map để tìm dữ liệu ở hệ thống nguồn và nơi nhận.
- [ ] Yêu cầu xóa được xác minh và kiểm tra phạm vi/ngoại lệ.
- [ ] Xóa/giới hạn được lan truyền tới bản sao thuộc phạm vi quản lý.
- [ ] Index/search/cache/export/queue được xử lý theo thiết kế.
- [ ] Vendor và subprocessor được gửi yêu cầu theo điều khoản.
- [ ] Backup và restore không làm sống lại dữ liệu đã xóa trái chính sách.
- [ ] Có bằng chứng xác nhận hoặc ghi rõ giới hạn/ngoại lệ.
- [ ] Không tuyên bố xóa toàn diện vượt quá những gì đã xác minh.

### Bằng chứng

Retention schedule, TTL config, deletion job report, test dữ liệu hết hạn, case xử lý quyền, xác nhận vendor và kết quả restore test có phạm vi.

**Gate:** Không phát hành nếu dữ liệu mới không có retention rule, luồng xóa tạo rủi ro nghiêm trọng chưa được kiểm soát hoặc không đáp ứng nghĩa vụ bắt buộc.

## 11. Bước 7 — Quyền của chủ thể dữ liệu

Quyền cụ thể, điều kiện, thời hạn và ngoại lệ phụ thuộc luật áp dụng. Bảng kiểm cần xác minh hệ thống hỗ trợ được các quyền liên quan, không hứa mọi dữ liệu đều phải xóa ngay lập tức.

### Checklist quyền

- [ ] Có kênh tiếp nhận yêu cầu và người chịu trách nhiệm.
- [ ] Có phương pháp xác minh danh tính phù hợp, không thu thập quá mức.
- [ ] Có khả năng tìm dữ liệu theo định danh/quan hệ đã thiết kế.
- [ ] Có khả năng cung cấp dữ liệu trong phạm vi được phép, không lộ dữ liệu người khác.
- [ ] Có quy trình chỉnh sửa dữ liệu sai và đồng bộ tới hệ thống phụ.
- [ ] Có quy trình xóa/hạn chế/phản đối khi quyền áp dụng.
- [ ] Có quy trình rút lại đồng ý khi đồng ý là căn cứ và quyền đó áp dụng.
- [ ] Có thể xác định bên nhận để phối hợp yêu cầu khi cần.
- [ ] Có cơ chế ghi ngoại lệ lưu giữ hợp lệ và giới hạn truy cập.
- [ ] Có bằng chứng ngày nhận, hành động, quyết định, kết quả và phản hồi.
- [ ] Nhân sự hỗ trợ được hướng dẫn không tiết lộ hồ sơ khi xử lý yêu cầu.

### Bằng chứng

Rights request workflow, data map/search, API/export test, sửa/xóa propagation test, vendor acknowledgment và tài liệu hướng dẫn nhân viên.

**Gate:** Nếu sản phẩm mới tạo dữ liệu mà tổ chức không thể tìm, quản lý hoặc đáp ứng nghĩa vụ quyền liên quan, phải đánh giá và khắc phục trước khi mở rộng xử lý.

## 12. Bước 8 — PIA/DPIA và đánh giá rủi ro

Screening phải xác định hoạt động có cần đánh giá chi tiết theo luật và chính sách hay không. Dữ liệu nhạy cảm, quy mô lớn, theo dõi có hệ thống, profiling hoặc công nghệ/mục đích mới có thể làm tăng nhu cầu đánh giá.

### Checklist screening và đánh giá

- [ ] Đã thực hiện screening cho thay đổi/release.
- [ ] Ghi rõ lý do cần hoặc không cần PIA/DPIA chi tiết.
- [ ] Xem xét nhóm chủ thể dễ bị tổn thương và dữ liệu nhạy cảm.
- [ ] Đánh giá quy mô, độ chi tiết, khả năng liên kết và thời hạn.
- [ ] Xem cả rủi ro do hệ thống hoạt động đúng thiết kế, không chỉ hacker.
- [ ] Rủi ro được mô tả bằng kịch bản và hậu quả đối với cá nhân.
- [ ] Đã cân nhắc phương án ít dữ liệu/ít xâm nhập hơn.
- [ ] Biện pháp giảm thiểu có owner và cách kiểm chứng.
- [ ] Rủi ro còn lại dựa trên kiểm soát đã triển khai/kiểm chứng.
- [ ] Có quyết định, điều kiện và người phê duyệt đúng thẩm quyền.
- [ ] Nghĩa vụ tham vấn/các bước pháp lý tiếp theo được xử lý khi áp dụng.
- [ ] Có trigger cập nhật assessment khi thay đổi hoặc phát hiện mới.

### Ví dụ kịch bản rủi ro

Không nên ghi: “Rủi ro privacy cao.”

Nên ghi: “SDK mới thu vị trí chính xác khi ứng dụng chạy nền, kể cả ngoài lúc người dùng sử dụng tính năng giao hàng. Nếu dữ liệu được lưu dài hạn và liên kết với tài khoản nhân viên, quản lý có thể suy ra nơi ở và thói quen cá nhân. Rủi ro giảm khi chỉ thu trong ca giao hàng, giới hạn độ chính xác, dừng thu khi tác vụ kết thúc và giới hạn người xem.”

### Bằng chứng

Screening, PIA/DPIA, risk register, phương án đã chọn, test control, phê duyệt và điều kiện trước phát hành.

**Gate:** Không phát hành hoạt động bắt buộc đánh giá/tham vấn mà chưa hoàn tất yêu cầu tương ứng; không dùng risk acceptance nội bộ để bỏ qua nghĩa vụ pháp lý bắt buộc.

## 13. Bước 9 — Kiểm thử kỹ thuật và xác minh cấu hình

Một tài liệu thiết kế đúng không chứng minh triển khai đúng. Trước production phải kiểm tra trên môi trường và cấu hình tương ứng.

### Checklist test

- [ ] Có test tích cực cho hành vi được phép.
- [ ] Có test tiêu cực cho hành vi không được phép.
- [ ] Test owner, tenant, field, role, purpose và trạng thái phiên khi liên quan.
- [ ] Test REST, GraphQL, RPC, storage, export và service-to-service.
- [ ] Test consent/preference trước và sau thay đổi khi áp dụng.
- [ ] Test TTL, deletion, backup/restore và dữ liệu hết hạn.
- [ ] Test log/trace, crash report và payload gửi vendor.
- [ ] Test quyền vendor/service account và thu hồi credential.
- [ ] Test mobile offline/cache và đổi tài khoản nếu có.
- [ ] Test xử lý lỗi, retry, timeout và queue.
- [ ] Test không tạo side effect trái phép khi request bị từ chối.
- [ ] Test dùng dữ liệu giả hoặc test account phù hợp.
- [ ] Expected result dựa trên policy được duyệt, độc lập với code đang test.
- [ ] Finding nghiêm trọng đã được khắc phục và regression test pass.

### Checklist cấu hình

- [ ] Production config khớp cấu hình đã review.
- [ ] Feature flag/tracking flag ở trạng thái được phê duyệt.
- [ ] Secret và token không nằm trong code, log hoặc artifact công khai.
- [ ] IAM, bucket, database role và network rule đúng scope.
- [ ] SDK/API endpoint đúng vendor, region và purpose.
- [ ] Retention, logging và deletion job đã bật.
- [ ] Rollback không vô tình bật lại luồng thu thập đã tắt hoặc phục hồi dữ liệu trái chính sách.
- [ ] Môi trường canary/blue-green không nhân đôi gửi dữ liệu ngoài kế hoạch.

### Bằng chứng

Test plan/result, CI report, security scan, config diff, network capture đã khử dữ liệu, test evidence và danh sách lỗi còn mở.

**Gate:** Lỗ hổng nghiêm trọng về phân quyền, lộ dữ liệu, chia sẻ ngoài phạm vi hoặc kiểm soát bắt buộc không hoạt động phải chặn phát hành thành phần bị ảnh hưởng.

## 14. Bước 10 — Logging, giám sát, ứng phó sự cố và phục hồi

Sau release, tổ chức cần phát hiện khi dữ liệu được truy cập, gửi, lưu hoặc sử dụng khác với thiết kế.

### Checklist logging/monitoring

- [ ] Sự kiện truy cập nhạy cảm được audit đủ dùng.
- [ ] Log không thu thập token, mật khẩu hoặc payload PII không cần.
- [ ] Quyền xem log và export log có giới hạn.
- [ ] Retention log có mục đích và thời hạn.
- [ ] Có cảnh báo truy cập bất thường, export lớn, chia sẻ mới hoặc lỗi xóa.
- [ ] Có theo dõi thay đổi schema, SDK, vendor, quyền và region.
- [ ] Có owner nhận alert và quy trình xử lý.
- [ ] Dashboard/metric không làm lộ thông tin cá nhân qua nhóm quá nhỏ hoặc filter tùy ý khi phù hợp.

### Checklist ứng phó

- [ ] Có incident contact và quy trình escalation.
- [ ] Vendor có kênh thông báo và phối hợp theo hợp đồng.
- [ ] Có khả năng xác định dữ liệu, chủ thể, hệ thống và bên nhận bị ảnh hưởng.
- [ ] Có cách thu hồi token, ngắt luồng hoặc hạn chế truy cập.
- [ ] Có quy trình bảo toàn bằng chứng phù hợp.
- [ ] Có người đánh giá nghĩa vụ thông báo theo luật áp dụng.
- [ ] Có kế hoạch phục hồi dữ liệu và kiểm tra tính toàn vẹn.
- [ ] Có bài học và cập nhật control sau sự cố.

Không dùng một thời hạn thông báo cố định cho mọi tình huống. Nghĩa vụ và thời điểm tính thời hạn phải xác định theo luật, vai trò và hoàn cảnh cụ thể.

### Bằng chứng

Incident playbook, contact list, tabletop exercise, alert routing, log access tests, backup/restore evidence và báo cáo diễn tập.

## 15. Bước 11 — Phê duyệt và quyết định Go/No-Go

Checklist chỉ hữu ích khi kết quả dẫn đến quyết định rõ ràng. Không nên tính tỷ lệ tick xanh rồi tự động phát hành.

| Vai trò | Điều cần xác nhận |
| --- | --- |
| Product owner | Mục đích, chức năng và phạm vi sản phẩm |
| Data/process owner | Dữ liệu, nguồn, luồng, retention và nhu cầu |
| Privacy/DPO hoặc đầu mối quyền riêng tư | Minh bạch, quyền, tác động và nghĩa vụ |
| Legal/compliance | Căn cứ, hợp đồng, chuyển dữ liệu và yêu cầu pháp lý khi cần |
| Security | Phân quyền, bảo mật, giám sát và ứng phó |
| Engineering/architecture | Triển khai, cấu hình, test và rollback |
| Vendor owner/procurement | DPA, subprocessor và điều kiện vendor |
| Risk approver | Rủi ro còn lại và quyết định trong thẩm quyền |

Không phải tổ chức nào cũng có cùng chức danh. Phải dùng mô hình trách nhiệm thực tế và bảo đảm người phê duyệt có thẩm quyền.

### Điều kiện GO

Có thể xem xét GO khi:
- Phạm vi và mục đích rõ.
- Căn cứ và nghĩa vụ bắt buộc đã được xử lý.
- Không còn finding nghiêm trọng chưa khắc phục.
- Control trọng yếu đã được xác minh.
- Vendor, chia sẻ, retention, deletion và quyền chủ thể có phương án thực thi.
- PIA/DPIA hoặc tham vấn bắt buộc đã hoàn thành khi áp dụng.
- Bằng chứng và owner được ghi nhận.
- Rủi ro còn lại nằm trong thẩm quyền chấp nhận và không vi phạm yêu cầu bắt buộc.
- Monitoring, incident và rollback plan đã sẵn sàng.

### Trường hợp NO-GO

Nên NO-GO hoặc giới hạn release nếu:
- Mục đích/căn cứ xử lý bắt buộc chưa rõ.
- Dữ liệu được gửi cho bên nhận chưa được phê duyệt.
- Phân quyền có lỗi nghiêm trọng hoặc lộ chéo tenant.
- Cơ chế lựa chọn cần thiết chưa hoạt động.
- Không có retention hoặc luồng xóa phù hợp cho dữ liệu mới.
- PIA/DPIA hoặc tham vấn bắt buộc chưa hoàn thành.
- Finding nghiêm trọng chưa khắc phục hoặc không có biện pháp bù đắp hợp lệ.
- Không thể xác định phạm vi dữ liệu và người bị ảnh hưởng khi có sự cố.

### Phê duyệt có điều kiện

Có thể chỉ phát hành một phần khi:
- Tính năng rủi ro cao được tắt bằng feature flag có kiểm chứng.
- Luồng vendor chưa hoàn tất được chặn hoàn toàn.
- Dữ liệu thật chưa được bật; chỉ dùng dữ liệu tổng hợp trong giai đoạn thử.
- Điều kiện được thực thi bằng control kỹ thuật và có owner/expiry.
- Không có nghĩa vụ pháp lý bắt buộc bị bỏ qua.

“Chúng ta sẽ sửa sau release” không phải điều kiện đủ. Nếu điều kiện phụ thuộc thao tác con người, cần cơ chế ngăn phát hành khi chưa hoàn thành.

## 16. Phân loại phát hiện và điều kiện

| Phân loại | Ví dụ | Hướng xử lý release |
| --- | --- | --- |
| Critical | Truy cập chéo tenant dữ liệu nhạy cảm; gửi dữ liệu sai bên nhận; thiếu căn cứ bắt buộc | No-Go cho phạm vi bị ảnh hưởng; điều tra và khắc phục |
| High | Control trọng yếu chưa hoạt động; retention/xóa tạo rủi ro lớn; chưa hoàn tất nghĩa vụ bắt buộc | Thông thường No-Go cho tính năng/luồng liên quan |
| Medium | Bằng chứng/monitoring chưa đầy đủ nhưng rủi ro đã giới hạn và đánh giá | Khắc phục trước hoặc phê duyệt điều kiện có thời hạn nếu phù hợp |
| Low | Vấn đề tài liệu/hiệu chỉnh ít ảnh hưởng, không làm sai hành vi control | Lập owner và hạn xử lý; theo dõi nếu được duyệt |
| Evidence gap | Chưa đủ bằng chứng để kết luận | Không tự chuyển thành PASS; yêu cầu bổ sung hoặc giới hạn phạm vi |

Mức độ cần xem hậu quả đối với cá nhân, số lượng và loại dữ liệu, khả năng khai thác, thời gian phơi bày, khả năng phát hiện/khắc phục và nghĩa vụ áp dụng. Không chỉ dựa trên ảnh hưởng tới doanh thu hoặc điểm CVSS.

## 17. Case study: phát hành tính năng phân tích hành vi ứng dụng

### Bối cảnh

Phiên bản 5.2 của ứng dụng mua sắm bổ sung analytics SDK. SDK có thể gửi ID thiết bị ổn định, tên màn hình và sự kiện click, URL/referrer, thời điểm và địa chỉ IP, thuộc tính phiên do SDK tự tạo. Nhóm sản phẩm muốn đo tỷ lệ hoàn tất thanh toán. Vendor cung cấp dashboard và có một số subprocessor.

### Bảng kiểm theo tình huống

| Check | Câu hỏi | Bằng chứng cần có |
| --- | --- | --- |
| Scope | SDK gửi những field nào và tới đâu? | Data flow, network capture |
| Purpose | Mỗi event phục vụ mục đích nào? | Purpose registry, product decision |
| Basis | Căn cứ xử lý nào áp dụng cho analytics? | Privacy/legal review |
| Minimize | Có cần ID ổn định và URL đầy đủ không? | Field mapping, schema allowlist |
| Transparency | Notice/lựa chọn đã phản ánh tracking chưa? | Notice version, UI test |
| Vendor | Vai trò, subprocessor và vùng xử lý là gì? | Vendor review, contract/DPA |
| Access | Ai xem raw event và export? | IAM config, role tests |
| Retention | Raw event, log, backup lưu bao lâu? | Retention config, TTL test |
| Rights | Có thể xử lý yêu cầu chủ thể và lựa chọn thay đổi không? | Request workflow, propagation test |
| Security | Payload, token, log được bảo vệ không? | Security test, access logs |
| DPIA | Có trigger đánh giá chi tiết không? | Screening và assessment |
| Monitoring | Có alert schema/recipient thay đổi không? | Dashboard, alert route |
| Rollback | Có thể tắt SDK/luồng gửi an toàn không? | Feature flag test, rollback runbook |

### Phát hiện trong staging

Network capture cho thấy SDK gửi cả URL có tham số chứa email thử nghiệm. Dashboard chỉ hiển thị event name và không làm lộ lỗi này. Bảng kiểm phải ghi FAIL ở data minimization và vendor payload. Đội kỹ thuật cần loại query parameter ở nguồn, test lại cả client và server-side events, rà soát log/vendor retention và xác minh event schema.

Nếu không thể bảo đảm payload không chứa dữ liệu ngoài mục đích, phải tắt luồng SDK hoặc hoãn phần tích hợp đến khi kiểm soát được. Không dùng ảnh chụp dashboard thay cho request thực tế.

### Quyết định

Tổ chức có thể phát hành phần ứng dụng không phụ thuộc SDK, trong khi giữ feature flag analytics ở trạng thái tắt, nếu trạng thái đó được kiểm chứng và không có đường gửi khác. Chỉ bật khi các điều kiện về mục đích, lựa chọn, payload, vendor và retention đã đạt.

## 18. Case study: mở rộng quyền nhân viên hỗ trợ

Một bản release bổ sung nút “xem lịch sử khách hàng” cho support agent. API mới trả danh sách đơn và địa chỉ giao hàng.

### Các câu hỏi release

- Agent có cần toàn bộ lịch sử hay chỉ dữ liệu liên quan ticket?
- Quyền được xác định theo role chung hay assignment/ticket cụ thể?
- Có cần hiển thị địa chỉ sau khi đơn đã hoàn tất?
- Có trường nào nên mask hoặc chỉ mở khi có lý do?
- Export/print có tạo rủi ro bổ sung không?
- Audit log ghi ai xem dữ liệu nhạy cảm và theo ticket nào?
- Quyền bị thu hồi khi chuyển nhóm hoặc đóng ticket thế nào?

### Test cases

| Test | Kỳ vọng |
| --- | --- |
| Agent được giao ticket xem dữ liệu liên quan | Allow trường cần thiết |
| Agent không được giao ticket xem cùng khách | Deny |
| Agent tenant A truy cập khách tenant B | Deny |
| Agent thêm query include=all | Không mở thêm trường |
| Ticket đóng/thu hồi | Quyền thay đổi theo policy |
| Export hàng loạt | Cần quyền riêng, scope và audit |
| Log truy cập | Không ghi dữ liệu gốc không cần |

Nếu test phát hiện truy cập chéo tenant, không thể dùng ngoại lệ “nhân viên nội bộ đáng tin” để cho phép phát hành. Phải sửa phân quyền ở server và kiểm tra lại mọi đường dữ liệu.

## 19. Case study: bổ sung tính năng AI tóm tắt ticket

Tổ chức muốn gửi nội dung ticket tới AI API để tạo bản tóm tắt cho agent. Ticket có thể chứa tên, email, số đơn, địa chỉ và thông tin do khách tự nhập.

### Checklist bổ sung cho AI

- [ ] Model/provider, endpoint, vùng xử lý và subprocessor đã xác định.
- [ ] Input được tối thiểu hóa; không gửi toàn bộ lịch sử nếu không cần.
- [ ] Điều khoản sử dụng dữ liệu, logging, training và human review được xác minh.
- [ ] Có giới hạn prompt, output, retention và abuse monitoring.
- [ ] Quyền truy cập ticket được kiểm tra trước khi tạo prompt.
- [ ] Model output không làm lộ dữ liệu ticket khác hoặc tạo nội dung sai ảnh hưởng khách.
- [ ] Có cơ chế agent xác minh nội dung trước khi dùng để ra quyết định.
- [ ] Request xóa/hạn chế và chấm dứt vendor có quy trình.
- [ ] PIA/DPIA screening xem quy mô, nhạy cảm và tác động.
- [ ] Có test dữ liệu giả và kiểm tra prompt/log/vendor payload.

Nếu nhà cung cấp không làm rõ việc giữ prompt hoặc sử dụng dữ liệu cho mục đích riêng, tổ chức không nên gửi ticket chứa dữ liệu cá nhân thật cho đến khi điều kiện được xác minh. Có thể thử nghiệm bằng dữ liệu tổng hợp nếu không tạo rủi ro tương tự.

## 20. Mẫu biên bản quyết định release

Mẫu sau giúp ghi lại kết quả thay vì chỉ lưu một checklist đã tick. Điều chỉnh theo quy trình phát hành của tổ chức.

~~~yaml
privacy_release_review:
  release_id: "APP-5.2"
  feature: "Behavior analytics"
  review_date: "2026-11-30"
  environment: "production"
  owner: "Product owner"
  scope:
    processing_activities:
      - "Thu thập sự kiện sử dụng ứng dụng"
      - "Chia sẻ sự kiện đã lọc với analytics provider"
    data_categories:
      - "Event metadata"
      - "Pseudonymous device/session identifier"
    data_subject_groups:
      - "Người dùng ứng dụng"
    recipients:
      - "Approved analytics provider"
  assessments:
    purpose_and_basis: "reviewed"
    minimization: "verified"
    transparency_and_choices: "verified"
    access_control: "verified"
    vendor_review: "conditional"
    retention_and_deletion: "verified"
    data_subject_rights: "reviewed"
    security_testing: "passed"
    pia_dpia_screening: "completed"
  findings:
    - id: "PRIV-REL-01"
      severity: "medium"
      status: "open"
      description: "Vendor deletion evidence pending"
      owner: "Vendor manager"
      due_date: "before_analytics_enablement"
  decision:
    result: "conditional_no_vendor_data_until_evidence"
    conditions:
      - "Confirm vendor deletion process"
      - "Keep analytics feature flag disabled"
    approver: null
    approved_at: null
  monitoring:
    owner: "Analytics platform"
    alerts:
      - "Unapproved event fields"
      - "Vendor destination change"
    review_triggers:
      - "New data field or purpose"
      - "New subprocessor"
      - "Incident or rights request issue"
  rollback:
    action: "Disable analytics collection and revoke integration credential"
    owner: "On-call engineering"
~~~

Đây là mẫu minh họa. Điều kiện trong quyết định phải được chuyển thành trạng thái kỹ thuật có thể kiểm chứng, không chỉ là ghi chú trong YAML. Ngày, tên release, vendor và kết quả trong mẫu không mô tả một hệ thống thật.

## 21. Checklist rollback và kế hoạch giảm tác động

Release có thể gặp lỗi sau khi bật traffic. Kế hoạch rollback cần xem **dữ liệu đã thu thập và đã chia sẻ**, không chỉ khả năng quay lại phiên bản code cũ.

- [ ] Xác định feature flag hoặc cơ chế dừng luồng thu thập/gửi dữ liệu.
- [ ] Xác định endpoint, SDK, credential, queue và webhook cần vô hiệu hóa.
- [ ] Có quyền thu hồi token/API key và xác minh token cũ.
- [ ] Job nền/retry không tiếp tục gửi sau rollback.
- [ ] Có kế hoạch bảo toàn bằng chứng nếu rollback do sự cố.
- [ ] Biết dữ liệu đã thu thập và bên nhận trong khoảng phơi bày.
- [ ] Có quy trình yêu cầu vendor ngừng xử lý/xóa hoặc giới hạn dữ liệu theo nghĩa vụ.
- [ ] Có owner quyết định thông báo/escalation.
- [ ] Rollback không làm hồi sinh dữ liệu đã xóa hoặc mở lại quyền sai.
- [ ] Có test rollback trước release với phạm vi phù hợp.

Rollback ứng dụng không tự xóa dữ liệu đã gửi tới vendor, file export, log hoặc backup. Nếu có vấn đề quyền riêng tư, cần kích hoạt cả quy trình incident/rights/deletion phù hợp.

## 22. Theo dõi sau phát hành

Một release PASS chỉ phản ánh bằng chứng tại thời điểm rà soát. Sau khi có dữ liệu thật và tải thực tế, các giả định có thể thay đổi.

### Checklist post-release

- [ ] Xác minh cấu hình production đúng bản đã phê duyệt.
- [ ] Kiểm tra event/payload thật ở phạm vi được phép, có masking.
- [ ] Theo dõi schema drift và field mới.
- [ ] Theo dõi bên nhận, region, subprocessor và endpoint thay đổi.
- [ ] Theo dõi truy cập bất thường, export, quyền admin và lỗi phân quyền.
- [ ] Theo dõi deletion/retention job và queue lỗi.
- [ ] Theo dõi yêu cầu chủ thể và khiếu nại liên quan.
- [ ] Xác nhận lựa chọn người dùng được thực thi sau các thay đổi phiên bản.
- [ ] Kiểm tra hiệu quả feature flag, kill switch và rollback.
- [ ] Theo dõi issue/exception cho đến khi có bằng chứng đóng.
- [ ] Review PIA/DPIA, data map và privacy notice khi có trigger.
- [ ] Lưu kết quả post-release review theo chính sách chứng cứ.

### Trigger đánh giá lại

- Thêm trường hoặc loại dữ liệu.
- Thêm mục đích hoặc thay đổi căn cứ.
- Thay SDK, vendor, subprocessor, model hoặc region.
- Thay API, database, event schema hoặc quyền truy cập.
- Tăng quy mô hoặc thời hạn lưu.
- Xuất hiện sự cố, khiếu nại, yêu cầu chủ thể không thể thực hiện.
- Test phát hiện control không hoạt động.
- Luật, tiêu chuẩn, hợp đồng hoặc hướng dẫn có liên quan thay đổi.

## 23. Các lỗi thường gặp khi dùng bảng kiểm

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Tick PASS vì có policy | Không chứng minh hệ thống thực hiện | Yêu cầu cấu hình/test phù hợp |
| Chỉ kiểm tra giao diện | API, log, cache và vendor vẫn có thể lộ dữ liệu | Kiểm tra end-to-end |
| Dùng cùng checklist cho mọi release mà không screening | Tốn công ở nơi không cần, bỏ sót nơi rủi ro cao | Tailor theo phạm vi/rủi ro |
| Không xác định owner cho từng mục | Không ai chịu trách nhiệm khi fail | Ghi owner và approver |
| Coi BLOCKED là PASS tạm | Thiếu bằng chứng bị che lấp | Giữ blocked, giới hạn hoặc hoãn |
| N/A không có lý do | Che giấu khoảng trống | Ghi căn cứ, phạm vi và người duyệt |
| Chỉ kiểm tra vendor trực tiếp | Bỏ sót subprocessor và support access | Vẽ chuỗi xử lý end-to-end |
| Coi consent banner là đủ | Backend/SDK vẫn gửi dữ liệu | Test network và server-side flow |
| Không test xóa và backup | Dữ liệu tồn tại sau thời hạn hoặc hồi sinh | Expiry, delete và restore test |
| Dùng risk acceptance để bỏ luật | Có thể tiếp tục hoạt động không đáp ứng nghĩa vụ | Legal review và thay đổi/hoãn |
| Không xem rollback sau chia sẻ | Dữ liệu đã rời hệ thống vẫn còn | Incident, vendor và deletion process |
| Không cập nhật sau release | Hành vi thực tế khác thiết kế | Monitoring và trigger review |

## 24. Bảng kiểm tổng hợp trong buổi go/no-go

Bảng dưới đây là bản rút gọn để họp phát hành. Các phần chi tiết ở trên cung cấp tiêu chí và bằng chứng cần thiết.

| Nhóm | Câu hỏi quyết định | Kết quả | Owner |
| --- | --- | --- | --- |
| Scope | Đã xác định hoạt động xử lý và thay đổi? |  |  |
| Purpose/basis | Mục đích và căn cứ phù hợp đã được xác minh? |  |  |
| Data minimization | Chỉ thu, lưu, trả và chia sẻ dữ liệu cần thiết? |  |  |
| Transparency | Thông báo và lựa chọn phản ánh đúng hành vi? |  |  |
| Access | Không có truy cập ngoài quyền ở object/field/tenant? |  |  |
| Vendor | Bên nhận, subprocessor, hợp đồng và vùng xử lý được duyệt? |  |  |
| Retention/deletion | Thời hạn và xóa trên các bản sao có kiểm chứng? |  |  |
| Rights | Quyền chủ thể liên quan có thể thực hiện? |  |  |
| PIA/DPIA | Screening/đánh giá/tham vấn bắt buộc đã hoàn tất? |  |  |
| Security/testing | Test và cấu hình trọng yếu đạt? |  |  |
| Incident/monitoring | Có alert, owner, playbook và bằng chứng? |  |  |
| Rollback | Có thể dừng luồng và xử lý dữ liệu đã chia sẻ? |  |  |
| Approval | Người có thẩm quyền đã xem gap và residual risk? |  |  |

### Biên bản Go/No-Go

- **Release ID/version:**
- **Phạm vi đã rà soát:**
- **Nhóm dữ liệu/chủ thể:**
- **Điểm FAIL/BLOCKED còn lại:**
- **Điều kiện hoặc ngoại lệ:**
- **Rủi ro còn lại và căn cứ:**
- **Quyết định:** GO / NO-GO / CONDITIONAL
- **Người phê duyệt và thời điểm:**
- **Owner theo dõi sau phát hành:**
- **Ngày/trigger review tiếp theo:**

Không để trường phê duyệt trống mà vẫn coi bản ghi là quyết định cuối cùng. Nếu chưa có người phê duyệt đúng thẩm quyền, trạng thái cần phản ánh release chưa được sign-off.

## 25. Bài tập thực hành

### Tình huống 1: Thêm trường vị trí chính xác

Ứng dụng giao hàng thêm chức năng cập nhật vị trí mỗi 10 giây. Trường vị trí được lưu 180 ngày và dashboard quản lý có thể xem lộ trình của mọi nhân viên.

Dùng checklist để xác định phạm vi, mục đích, tính cần thiết, nhóm chủ thể, phân quyền, retention, minh bạch, rủi ro và điều kiện release.

Gợi ý:
- Có cần thu ngoài thời gian đang giao hàng không?
- Có thể giảm tần suất hoặc độ chính xác không?
- Quản lý cần lộ trình cá nhân hay chỉ chỉ số tổng hợp?
- Ai xem dữ liệu, trong bao lâu và có audit không?
- Dữ liệu hết hạn được xóa ở database, map cache, export và backup ra sao?
- Có cần PIA/DPIA theo tiêu chí áp dụng không?

### Tình huống 2: Dùng dữ liệu ticket để cải thiện AI

Một nhóm muốn gửi ticket khách hàng cho dịch vụ AI để tóm tắt và sau đó dùng hội thoại để fine-tune model nội bộ.

Phân biệt mục đích inference với training; xác định vendor/subprocessor, data provenance, căn cứ, lựa chọn, log/retention, quyền chủ thể, output và đánh giá tác động. Không giả định quyền phục vụ support tự động mở rộng sang huấn luyện.

### Tình huống 3: Export dữ liệu cho đối tác marketing

Một release bổ sung webhook gửi email băm và ID thiết bị cho đối tác. Nhóm sản phẩm cho rằng dữ liệu đã băm nên không cần cập nhật privacy notice.

Kiểm tra khả năng liên kết, mục đích marketing, căn cứ, quyền lựa chọn, bên nhận, hợp đồng, vùng xử lý và dữ liệu đã gửi. Xác định test để chứng minh lựa chọn từ chối ngăn cả client và server-side event.

### Tình huống 4: Tính năng xóa hồ sơ

Giao diện xác nhận “đã xóa tài khoản”, nhưng dữ liệu vẫn trong search index, analytics và backup.

Vẽ data map, phân biệt deletion request với kết quả xóa theo từng hệ thống, xác định ngoại lệ lưu giữ hợp lệ, test restore và tạo bằng chứng phản hồi. Không ghi PASS chỉ dựa vào thông báo trên giao diện.

### Câu hỏi tự đánh giá

1. Vì sao một release không có tính năng mới vẫn có thể ảnh hưởng tới quyền riêng tư?
2. Sự khác nhau giữa PASS, BLOCKED, FAIL và N/A là gì?
3. Vì sao phải kiểm tra payload thực thay vì chỉ xem schema hoặc privacy notice?
4. Khi nào một finding cần chặn release?
5. Nếu vendor chưa có bằng chứng xóa, có thể phát hành tính năng không gửi dữ liệu cho vendor không? Điều kiện nào cần test?
6. Tại sao xóa record trong database chính không chứng minh dữ liệu đã được xóa mọi nơi?
7. Cần kiểm tra những gì khi thay đổi lựa chọn của người dùng?
8. Vì sao rollback code không tự thu hồi dữ liệu đã gửi cho đối tác?
9. Ai có thể chấp nhận rủi ro còn lại và giới hạn của quyết định đó là gì?
10. Những sự kiện nào sau release cần kích hoạt review lại?

## 26. Kết luận

**Bảng kiểm trước khi phát hành** giúp biến yêu cầu bảo vệ quyền riêng tư thành quyết định phát hành có bằng chứng. Bảng kiểm bắt đầu từ phạm vi và mục đích xử lý, sau đó rà soát dữ liệu, căn cứ, giảm thiểu, minh bạch, lựa chọn, truy cập, chia sẻ, retention, deletion, quyền của chủ thể, PIA/DPIA, bảo mật và khả năng ứng phó.

Một quyết định GO chỉ có cơ sở khi các kiểm soát trọng yếu đã được triển khai và xác minh, nghĩa vụ bắt buộc được đáp ứng, rủi ro còn lại được người có thẩm quyền xem xét và kế hoạch monitoring/rollback đã sẵn sàng. Khi thiếu bằng chứng hoặc còn lỗi nghiêm trọng, cần giữ trạng thái BLOCKED/FAIL, thu hẹp phạm vi hoặc hoãn phát hành. Sau release, tiếp tục giám sát và đánh giá lại khi mục đích, dữ liệu, vendor, kiến trúc hoặc rủi ro thay đổi.
