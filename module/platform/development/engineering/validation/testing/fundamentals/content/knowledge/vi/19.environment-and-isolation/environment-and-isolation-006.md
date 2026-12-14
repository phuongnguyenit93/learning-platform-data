# Cô lập tệp, dữ liệu, cổng mạng và tài khoản kiểm thử

> **Chương:** Môi trường và cô lập  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro.

## 1. Vì sao cần cô lập môi trường kiểm thử?

Một nhóm QA chạy hai bộ kiểm thử đặt vé song song. Cả hai cùng dùng một tài khoản khách, một ghế A12, một thư mục tải file và một cổng dịch vụ cố định. Test thứ nhất giữ ghế; test thứ hai bắt đầu ngay sau đó và nhận thông báo ghế đã được giữ. Một test khác ghi đè file kết quả của test trước. Khi một service khởi động, nó chiếm cổng mà service của test còn lại đang dùng. Cuối cùng, một tester đăng nhập bằng tài khoản quản trị dùng chung và thay đổi dữ liệu mà các test khác đang dựa vào.

Nhóm nhìn thấy nhiều lỗi chập chờn, nhưng không biết lỗi đến từ sản phẩm hay do các test can thiệp lẫn nhau.

**Cô lập môi trường kiểm thử (test environment isolation)** là cách tổ chức tài nguyên, dữ liệu, danh tính và dependency sao cho một test hoặc một nhóm test có thể thực hiện trong phạm vi xác định, không vô tình làm thay đổi điều kiện của test khác hoặc hệ thống ngoài phạm vi. Cô lập giúp kiểm soát tác động, làm kết quả đáng tin cậy và hỗ trợ tái hiện failure.

Bài này tập trung vào bốn vùng thường gây xung đột:
- **Tệp và thư mục:** file tạm, upload/download, log, artifact, tên file và quyền truy cập.
- **Dữ liệu:** database, bản ghi, tenant, cache, queue, object storage và fixture.
- **Cổng mạng và dịch vụ:** port, process, endpoint, network namespace và dependency.
- **Tài khoản và danh tính:** user, role, session, token, tenant và quyền sở hữu dữ liệu.

Cô lập không nhất thiết có nghĩa mỗi test phải có một máy chủ riêng. Có thể cô lập bằng namespace, fixture, transaction, container, tài khoản riêng, port động hoặc cơ chế reset có kiểm soát. Mức cô lập cần phù hợp với rủi ro, khả năng song song và chi phí vận hành.

### Mục tiêu học tập

Sau bài này, người học có thể:
- Giải thích vì sao thiếu cô lập làm sai lệch kết quả kiểm thử.
- Thiết kế vùng lưu trữ riêng cho file, log và artifact.
- Cô lập dữ liệu bằng fixture, namespace, tenant, transaction và cleanup.
- Quản lý cổng mạng, process và dependency để tránh xung đột.
- Chuẩn bị tài khoản, role, session và token riêng cho từng mục đích kiểm thử.
- Tổ chức test chạy song song mà không tranh chấp tài nguyên.
- Phân biệt failure của sản phẩm với failure do môi trường hoặc test interference.
- Thiết kế setup, teardown, reset và bằng chứng để test lặp lại được.

## 2. Nguyên tắc cốt lõi của cô lập

Một thiết kế cô lập tốt bắt đầu từ việc xác định tài nguyên nào được dùng chung, tài nguyên nào phải riêng và ai chịu trách nhiệm tạo/dọn dẹp chúng.

### 2.1. Các nguyên tắc

1. **Ownership rõ ràng:** mỗi tài nguyên có owner hoặc execution sở hữu; biết ai tạo, ai dùng và ai được dọn.
2. **Namespace riêng:** tên file, record, queue, bucket, account hoặc port mapping không va chạm giữa các test.
3. **Least privilege:** tài khoản và process chỉ có quyền cần thiết cho test.
4. **Deterministic setup:** trạng thái ban đầu được tạo theo cách có thể lặp lại và xác minh.
5. **Cleanup an toàn:** chỉ dọn tài nguyên thuộc execution hiện tại, không xóa nhầm dữ liệu khác.
6. **Dependency có kiểm soát:** dịch vụ ngoài được thay bằng mock/sandbox khi phù hợp; khi kiểm tra tích hợp thật, ghi rõ endpoint và phiên bản.
7. **Evidence đầy đủ:** lưu execution ID, build, environment, tài nguyên được cấp và kết quả.
8. **Failure containment:** nếu một test lỗi hoặc bị hủy, tác động không lan sang test khác.

### 2.2. Phân biệt cô lập với việc tạo thêm nhiều môi trường

Tạo nhiều môi trường không tự động tạo ra cô lập. Hai container có thể vẫn dùng chung database schema, thư mục host, tài khoản hoặc queue. Ngược lại, một môi trường dùng chung vẫn có thể chạy nhiều test an toàn nếu mỗi execution có namespace, dữ liệu, account và resource boundary riêng.

Hãy xem cô lập theo tài nguyên và quyền sở hữu, không chỉ theo tên môi trường như dev, QA, staging hay UAT.

## 3. Xác định phạm vi cô lập trước khi chạy test

Trước khi chuẩn bị môi trường, lập danh sách tài nguyên mà test sẽ đọc, ghi, chiếm giữ hoặc gọi tới.

| Tài nguyên | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| File system | Test ghi file ở đâu? Tên có thể trùng không? | Thư mục artifact riêng theo execution. |
| Database | Bản ghi/tenant/schema nào được dùng? | Namespace dữ liệu cho RUN-042. |
| Cache | Key có thể bị test khác ghi đè không? | Prefix riêng theo run. |
| Queue/event | Message nào thuộc test? | Topic hoặc correlation ID riêng. |
| Network port | Service nào lắng nghe ở port nào? | Port động được cấp khi khởi động. |
| Process/container | Ai tạo và dừng process? | Container label gắn execution ID. |
| Account/session | Danh tính nào dùng cho test? | User H1 dành riêng cho run. |
| External service | Endpoint là sandbox hay production? | Payment sandbox với test reference. |
| Secret/token | Ai được đọc và thời hạn bao lâu? | Token ngắn hạn, scope tối thiểu. |

### 3.1. Bản đồ ownership

Một bảng ownership có thể ghi:

| Resource | Owner | Namespace/key | Lifecycle | Cleanup |
|---|---|---|---|---|
| File artifact | RUN-042 | run-042/ | Tạo khi chạy | Xóa hoặc lưu theo retention |
| Booking data | RUN-042 | tenant-test-042 | Setup đến teardown | Reset namespace |
| API process | RUN-042 | process/container label | Trong test | Dừng đúng process |
| Port mapping | RUN-042 | port được cấp động | Khi process sống | Release khi dừng |
| Test account | Suite booking | user alias riêng | Theo lịch suite | Reset trạng thái/disable |
| Payment sandbox ref | RUN-042 | PAY-TEST-042 | Theo test | Đối soát/void theo quy trình sandbox |

Ownership cần rõ cả khi test bị timeout, process crash hoặc pipeline bị hủy. Cleanup không thể chỉ chạy ở đường thành công.

## 4. Cô lập tệp và thư mục

File là một trong những tài nguyên dễ bị chia sẻ ngoài ý muốn. Các test có thể cùng ghi vào một tên file, dùng chung thư mục tạm hoặc đọc artifact còn sót từ lần chạy trước.

### 4.1. Những failure thường gặp

- Test A ghi report.csv trong khi Test B cũng ghi cùng đường dẫn.
- Test B đọc file upload cũ vì setup không xóa dữ liệu trước.
- Hai test cùng tạo ảnh có tên screenshot.png và ghi đè lẫn nhau.
- Một test cleanup xóa cả thư mục dùng chung.
- Test phụ thuộc đường dẫn tuyệt đối chỉ tồn tại trên máy của người viết.
- File tạm bị bỏ lại và làm test sau hiểu nhầm trạng thái.
- File được tạo nhưng chưa flush/close trước khi test khác đọc.
- Test đọc nhầm artifact từ build hoặc execution trước.

### 4.2. Tạo thư mục riêng theo execution

Mỗi execution nên có một root directory riêng, ví dụ:

~~~text
test-artifacts/
  run-042/
    input/
    output/
    downloads/
    screenshots/
    logs/
    reports/
  run-043/
    input/
    output/
    downloads/
    screenshots/
    logs/
    reports/
~~~

Cấu trúc này giúp:
- Test biết rõ vùng được phép ghi.
- Nhiều run không dùng chung tên file.
- Artifact có thể truy vết về execution.
- Cleanup giới hạn trong root directory thuộc run.

Có thể dùng một thư mục tạm do framework tạo, miễn là đường dẫn được truyền vào test và có vòng đời rõ.

### 4.3. Đặt tên file có namespace

Thay vì tên chung như result.json, có thể dùng:
- run-042-booking-response.json
- run-042-seat-a12-screenshot.png
- run-042-payment-callback.log

Không đưa thông tin nhạy cảm vào tên file. Namespace nên dựa trên execution ID hoặc dữ liệu giả lập, không dùng email, số điện thoại hay token thật.

### 4.4. Kiểm tra quyền và đường dẫn

- Test chỉ ghi trong thư mục được cấp.
- Không ghi đè file nguồn hoặc artifact của execution khác.
- Không dùng thư mục production hoặc thư mục cá nhân làm nơi lưu test tạm.
- Kiểm tra file có thực sự được tạo và có nội dung trước khi đọc.
- Xử lý tên file chứa dấu, khoảng trắng hoặc ký tự đặc biệt theo hệ điều hành.
- Tránh tin đường dẫn do input không đáng tin cung cấp; kiểm tra path traversal và giới hạn root.
- Dùng quyền đọc/ghi tối thiểu cho process.

Khi kiểm tra upload, cần test cả file hợp lệ, file sai định dạng và file vượt giới hạn trong vùng test riêng. Không để file test được phục vụ công khai hoặc truy cập từ người dùng ngoài phạm vi.

### 4.5. Cleanup file an toàn

Cleanup nên:
1. Xác định execution root từ metadata đã cấp.
2. Xác minh đường dẫn nằm trong root được phép.
3. Chỉ xóa tài nguyên do execution tạo.
4. Ghi nhận cleanup thành công/thất bại.
5. Có retention policy cho log và artifact cần phục vụ điều tra.

Không dùng wildcard rộng hoặc đường dẫn suy đoán để xóa file. Nếu test bị hủy giữa chừng, job dọn dẹp cần dựa vào ownership label và thời hạn hết hạn để thu hồi đúng tài nguyên.

## 5. Cô lập dữ liệu trong database

Database thường là điểm xung đột lớn nhất vì nhiều test cùng đọc/ghi trạng thái nghiệp vụ.

### 5.1. Cách test có thể can thiệp lẫn nhau

- Test A tạo khách H1; Test B sửa email hoặc role của H1.
- Test A giữ ghế A12; Test B kỳ vọng ghế AVAILABLE.
- Test A xóa order mà Test B đang dùng.
- Test chạy lại gặp unique constraint vì dữ liệu cũ còn sót.
- Test song song cùng cập nhật một record.
- Một test cleanup dữ liệu chung sau khi test khác vừa tạo.
- Một test đọc replica chưa đồng bộ và kết luận dữ liệu bị mất.

### 5.2. Các chiến lược cô lập

| Chiến lược | Cách hoạt động | Phù hợp khi |
|---|---|---|
| Database/schema riêng | Mỗi worker hoặc execution có database/schema riêng. | Cần cách ly mạnh, có khả năng tạo nhanh. |
| Tenant/namespace riêng | Dữ liệu gắn tenant hoặc namespace riêng. | Sản phẩm hỗ trợ multi-tenant hoặc partition logic. |
| ID namespace | Mỗi run tạo ID duy nhất và chỉ truy vấn dữ liệu thuộc run. | Chia sẻ database nhưng cần tránh trùng record. |
| Transaction rollback | Thay đổi nằm trong transaction và rollback sau test. | Test ở ranh giới transaction phù hợp, không có side effect ngoài DB. |
| Fixture/reset | Tạo trạng thái ban đầu và reset theo kịch bản. | Bộ test có dữ liệu chuẩn và quy trình reset đáng tin. |
| Snapshot/clone | Tạo bản sao dữ liệu đại diện cho execution. | Test migration hoặc dữ liệu phức tạp cần trạng thái nhất quán. |

Không có chiến lược nào phù hợp mọi loại test. Transaction rollback không thể tự hoàn tác email đã gửi, message đã phát hoặc giao dịch với external provider. Tenant riêng cũng không đủ nếu cache hoặc queue không phân tách tenant.

### 5.3. Namespace cho dữ liệu

Có thể dùng execution ID làm prefix hoặc field ownership:

- customer: H1-RUN042
- order: O-RUN042-001
- payment reference: P-RUN042-001
- hold: HOLD-RUN042-A12

Đây là ví dụ minh họa. Dùng ID hợp lệ theo schema thực tế và không nhúng dữ liệu nhạy cảm.

Khi truy vấn hoặc cleanup, luôn giới hạn theo namespace/owner. Không dùng câu lệnh xóa rộng trên bảng dùng chung.

### 5.4. Setup, reset và teardown

Một vòng đời dữ liệu nên có:
1. **Allocate:** cấp namespace hoặc database/schema cho run.
2. **Setup:** tạo fixture và trạng thái ban đầu.
3. **Verify setup:** truy vấn hoặc gọi API xác nhận fixture đúng.
4. **Execute:** chạy test.
5. **Capture evidence:** lưu request ID, trạng thái và kết quả.
6. **Teardown:** dọn dữ liệu do run sở hữu.
7. **Verify cleanup:** xác nhận tài nguyên đã được thu hồi hoặc ghi rõ lý do giữ lại.

Nếu cần giữ dữ liệu sau failure để điều tra, đánh dấu retention và owner; không để dữ liệu tồn tại vô thời hạn mà không ai chịu trách nhiệm.

## 6. Transaction rollback không phải giải pháp cho mọi side effect

Rollback hữu ích nhưng có giới hạn.

Ví dụ một test:
- Tạo order trong transaction.
- Gọi payment provider sandbox.
- Phát message lên queue.
- Gửi email xác nhận.
- Sau đó rollback database transaction.

Database có thể quay lại trạng thái cũ, nhưng payment provider, queue và email không tự động quay lại. Hệ thống lúc này không nhất quán.

### 6.1. Cách xử lý side effect

- Dùng sandbox hoặc mock cho dependency ngoài khi mục tiêu không cần kiểm tra thật.
- Dùng outbox/test transport có thể quan sát và dọn message.
- Dùng email sink nội bộ thay vì gửi ra người nhận thật.
- Dùng payment test reference và quy trình void/refund sandbox.
- Gắn correlation ID để tìm đúng side effect.
- Thiết kế cleanup hoặc compensation action rõ ràng.
- Tách test transaction thuần với test tích hợp end-to-end.

Không giả định rollback database đồng nghĩa toàn bộ hệ thống đã được reset.

## 7. Cô lập dữ liệu qua cache, queue và object storage

Dữ liệu không chỉ nằm trong database.

### 7.1. Cache

Rủi ro:
- Key cố định bị test khác ghi đè.
- Cache cũ khiến test đọc trạng thái trước setup.
- Cleanup xóa cache dùng chung.
- TTL khiến test thất bại ngẫu nhiên theo thời gian.

Biện pháp:
- Dùng key prefix/namespace theo run hoặc tenant.
- Ghi rõ TTL và cơ chế invalidation.
- Xóa đúng key thuộc run.
- Khi test cache behavior, xác minh cache state thay vì vô tình bỏ qua nó.
- Không dùng thao tác flush toàn bộ cache trên môi trường chia sẻ.

### 7.2. Queue và event

Rủi ro:
- Consumer của test khác nhận message.
- Message cũ còn trong queue.
- Retry tạo bản sao.
- Test đọc nhầm event từ run trước.
- Consumer xử lý bất đồng bộ sau khi test đã cleanup.

Biện pháp:
- Dùng queue/topic hoặc routing key riêng khi có thể.
- Gắn correlation ID, event ID và execution ID.
- Chờ điều kiện xử lý quan sát được thay vì sleep tùy ý.
- Xác định consumer group và subscription ownership.
- Có cách drain/cleanup message thuộc run.
- Kiểm tra idempotency và duplicate delivery theo mục tiêu.

### 7.3. Object storage

- Bucket/container riêng hoặc prefix theo execution.
- Policy quyền truy cập chỉ cho run cần thiết.
- Không ghi file vào bucket production.
- Dùng object key duy nhất và metadata owner.
- Kiểm tra cleanup theo prefix có giới hạn.
- Giữ artifact cần điều tra theo retention policy.

## 8. Cô lập cổng mạng và process

Các service kiểm thử thường cần lắng nghe trên cổng mạng. Nếu nhiều test dùng cùng một port cố định, chúng có thể tranh chấp hoặc gửi request nhầm process.

### 8.1. Những failure thường gặp

- Service A chiếm port 8080; service B khởi động thất bại.
- Test B gửi request tới service A đang chạy từ lần trước.
- Process cũ chưa dừng, khiến test mới dùng nhầm version.
- Hai container publish cùng host port.
- Port được giải phóng rồi bị process khác chiếm trước khi test bind.
- Health check thành công với process sai hoặc service chưa sẵn sàng.
- Test gọi endpoint thật ngoài dự kiến do base URL cấu hình nhầm.

### 8.2. Ưu tiên port động hoặc port được cấp

Nếu framework/hệ điều hành hỗ trợ, yêu cầu port khả dụng khi service khởi động và lấy port thực tế từ service handle. Tránh chọn một port bằng cách kiểm tra rảnh trước rồi mới bind sau, vì có khoảng thời gian race giữa hai thao tác.

Trong môi trường container, có thể để service dùng port nội bộ ổn định nhưng publish ra host bằng port động. Test cần đọc endpoint được cấp thay vì hard-code host port.

### 8.3. Quản lý process ownership

Mỗi test run cần biết:
- Process/container nào do run tạo.
- PID/container ID hoặc label.
- Port mapping.
- Log và health endpoint.
- Cách dừng process.
- Timeout khởi động và điều kiện readiness.

Không kết thúc process chỉ vì nó đang dùng port dự kiến; xác minh process đó thuộc execution hiện tại. Không kill process dùng chung hoặc service của người khác.

### 8.4. Readiness khác với port đang mở

Một port đã lắng nghe chưa chứng minh service sẵn sàng. Readiness có thể cần:
- Dependency kết nối được.
- Migration hoàn tất.
- Cache/fixture đã khởi tạo.
- Consumer đã subscribe.
- Health state chuyển sang READY.

Test nên chờ health/readiness condition có giới hạn thời gian và ghi log nếu timeout.

## 9. Cô lập network và endpoint bên ngoài

Một test có thể vô tình gọi production hoặc một endpoint chia sẻ với test khác.

### 9.1. Phân biệt môi trường endpoint

- **Local:** service chạy trên máy hoặc container của test.
- **Test/staging:** môi trường chia sẻ được phê duyệt cho kiểm thử.
- **Sandbox:** môi trường thử của nhà cung cấp.
- **Mock/stub:** dependency giả lập theo contract.
- **Production:** hệ thống thật; không dùng cho test tùy tiện.

Mỗi endpoint nên được cấu hình rõ và hiển thị trong execution metadata.

### 9.2. Guardrail chống gọi nhầm production

- Dùng allowlist endpoint theo môi trường.
- Không đặt production URL làm default trong test config.
- Tách secret sandbox và production.
- Chặn egress tới host không được phép trong môi trường CI khi phù hợp.
- Kiểm tra base URL trước khi chạy test có side effect.
- Dùng dữ liệu nhận diện rõ là test.
- Yêu cầu phê duyệt riêng cho bất kỳ hoạt động kiểm thử production nào theo quy trình tổ chức.

Không dựa vào tên biến môi trường đơn lẻ. Hãy kiểm tra URL thực tế, credential scope và network boundary.

### 9.3. Mock hay tích hợp thật?

| Lựa chọn | Ưu điểm | Giới hạn |
|---|---|---|
| Mock/stub | Nhanh, ổn định, kiểm soát phản hồi. | Không chứng minh tích hợp thật hoạt động. |
| Sandbox provider | Kiểm tra contract/tích hợp trong môi trường thử. | Không hoàn toàn giống production. |
| Dependency thật trong test env | Bằng chứng gần thực tế hơn. | Tốn tài nguyên, dễ biến động và cần kiểm soát dữ liệu. |

Chọn theo mục tiêu. Unit/component test thường không cần gọi payment provider thật; một số integration/acceptance test cần sandbox để xác minh contract và callback.

## 10. Cô lập tài khoản, role và session

Tài khoản dùng chung là nguyên nhân phổ biến gây test không ổn định và rò rỉ trạng thái.

### 10.1. Vấn đề của tài khoản dùng chung

- Một test đổi mật khẩu hoặc trạng thái tài khoản, test khác không đăng nhập được.
- Một test nâng role thành ADMIN, test khác vô tình chạy với quyền quá cao.
- Session/cookie dùng chung làm test nhầm danh tính.
- MFA hoặc rate limit bị kích hoạt do nhiều test đăng nhập đồng thời.
- Một test thay đổi tenant/organization đang chọn.
- Token bị thu hồi hoặc hết hạn giữa chừng.
- Audit log không thể phân biệt ai thực hiện hành động.

### 10.2. Tạo danh tính theo vai trò và execution

Có thể chuẩn bị:
- CUSTOMER-RUN042: khách hàng của test run.
- BOXOFFICE-RUN042: nhân viên quầy.
- SUPPORT-RUN042: nhân viên hỗ trợ.
- FINANCE-RUN042: người dùng tài chính.
- ADMIN-SETUP: tài khoản setup có kiểm soát, không dùng cho test quyền thông thường.

Không cần tạo một tài khoản mới cho mọi test nếu hệ thống có account pool an toàn và cơ chế reset. Nhưng test song song cần danh tính hoặc session độc lập khi trạng thái có thể thay đổi.

### 10.3. Tách role test khỏi quyền setup

Một tài khoản setup có quyền cao có thể tạo dữ liệu, nhưng test cần xác minh quyền CUSTOMER phải thực thi bằng tài khoản CUSTOMER. Nếu dùng ADMIN để chạy, test có thể pass sai vì quyền vượt mức.

Nguyên tắc:
- Setup account chỉ dùng để tạo fixture và có phạm vi tối thiểu cần thiết.
- Test actor dùng role thực tế của tình huống.
- Không tái sử dụng token giữa các role.
- Xác minh quyền trước khi test.
- Ghi user/role/tenant alias trong execution, không ghi credential.

### 10.4. Session, cookie và token

- Tạo session riêng cho mỗi browser context hoặc execution.
- Không chia sẻ cookie jar giữa test.
- Token có scope tối thiểu và thời hạn phù hợp.
- Không log token hoặc secret.
- Thu hồi hoặc hết hạn token sau test theo chính sách.
- Kiểm tra logout/session invalidation nếu thuộc test basis.
- Xử lý MFA/test identity theo cơ chế được phê duyệt, không bỏ qua kiểm soát bảo mật của hệ thống thật.

## 11. Cô lập tenant và quyền sở hữu dữ liệu

Với ứng dụng multi-tenant, chỉ dùng account riêng chưa đủ nếu nhiều account cùng truy cập một tenant hoặc dữ liệu được phân tách theo organization.

### 11.1. Các ranh giới cần kiểm tra

- Tenant/organization.
- Project/workspace.
- Owner của order/file/resource.
- Role và permission.
- Shared resource được cấp quyền rõ.
- Dữ liệu global hoặc catalog dùng chung.

Ví dụ H1 thuộc tenant T1, H2 thuộc tenant T2. Test cần xác minh H2 không thể xem order của H1, kể cả khi biết order ID. Setup cần tạo dữ liệu ở cả hai tenant và giữ quyền riêng biệt.

### 11.2. Không để tenant setup làm sai kết quả

Nếu setup account có thể truy cập mọi tenant, việc dùng account này để kiểm tra cách ly tenant là không hợp lệ. Hãy dùng actor thuộc tenant cần thử và xác minh dữ liệu bằng một kênh quản trị riêng có quyền đọc phù hợp.

## 12. Cô lập trong kiểm thử song song

Chạy song song giảm thời gian feedback nhưng tăng nguy cơ tranh chấp tài nguyên.

### 12.1. Những điều kiện cần riêng

- File/artifact root.
- Database namespace hoặc ID prefix.
- Test account/session.
- Queue/correlation ID.
- Port/process/container.
- External reference và fixture.
- Log/output destination.

### 12.2. Những tài nguyên có thể dùng chung

Có thể chia sẻ nếu được thiết kế rõ:
- Image/container base bất biến.
- Read-only catalog hoặc seed.
- Mock server stateless.
- Schema/contract artifact versioned.
- Dependency sandbox có quota và isolation phù hợp.

Tài nguyên dùng chung cần có chính sách concurrency, rate limit và cleanup; không mặc định read-only vì một số hệ thống có cache, counter hoặc audit side effect.

### 12.3. Nhận diện test interference

Dấu hiệu:
- Test pass khi chạy riêng nhưng fail khi chạy suite.
- Kết quả phụ thuộc thứ tự.
- Failure chỉ xuất hiện khi chạy song song.
- Log có ID của execution khác.
- Record hoặc file bị thay đổi bởi actor không thuộc run.
- Port/process được tái sử dụng ngoài dự kiến.

Khi gặp, chạy lại theo cách có kiểm soát:
1. Ghi execution ID, thời điểm và thứ tự.
2. So sánh dữ liệu/namespace.
3. Kiểm tra file, port, process, account và queue ownership.
4. Chạy độc lập để đối chiếu.
5. Nếu lỗi chỉ xuất hiện khi song song, kiểm tra race và shared resource.
6. Phân loại là product defect, test defect hay environment interference dựa trên bằng chứng.

Không tự động đánh dấu flaky rồi bỏ qua. Một lỗi concurrency có thể là defect thực của sản phẩm.

## 13. Setup và teardown có thể lặp lại

Một test environment nên được mô tả như một vòng đời, không phải một tập thao tác thủ công khó nhớ.

~~~mermaid
flowchart TD
    A["Allocate execution ID"] --> B["Create isolated namespace"]
    B --> C["Prepare files, data, accounts, ports"]
    C --> D["Verify setup and readiness"]
    D --> E["Execute tests and capture evidence"]
    E --> F{"Keep evidence/resource?"}
    F -->|No| G["Cleanup owned resources"]
    F -->|Yes| H["Mark retention owner and expiry"]
    G --> I["Verify cleanup"]
    H --> I
    I --> J["Close execution"]
~~~

### 13.1. Setup cần có kết quả xác nhận

Không chỉ gọi script setup rồi giả định thành công. Kiểm tra:
- Fixture đã được tạo đủ.
- Quan hệ và trạng thái đúng.
- Account có role/tenant dự kiến.
- File root có thể đọc/ghi.
- Port/service đúng endpoint.
- Dependency đã sẵn sàng.
- Không có tài nguyên trùng từ run cũ.

### 13.2. Teardown phải chạy cả khi failure

Teardown cần xử lý:
- Test pass.
- Test fail.
- Test timeout.
- Process crash.
- Pipeline bị hủy.
- Người dùng dừng run.

Dùng cơ chế finally/cleanup hook hoặc job thu hồi độc lập. Nếu cleanup thất bại, ghi cảnh báo và để resource có owner/TTL để xử lý; không xóa rộng để “dọn cho sạch”.

### 13.3. TTL và garbage collection

Với tài nguyên tạo theo run, có thể gắn:
- owner/execution ID.
- createdAt.
- expiresAt/TTL.
- resource type.
- retention policy.
- cleanup status.

Một garbage collector chỉ thu hồi tài nguyên hết hạn và thuộc namespace quản lý; cần có allowlist và log. Không dựa vào tên gần giống để quyết định xóa.

## 14. Ví dụ tổng hợp: cô lập một test đặt vé

### 14.1. Mục tiêu

Xác minh hai execution độc lập có thể chạy luồng giữ ghế mà không tranh chấp file, dữ liệu, port hoặc tài khoản.

### 14.2. Tài nguyên cấp cho mỗi execution

| Resource | RUN-042 | RUN-043 |
|---|---|---|
| File root | artifacts/run-042 | artifacts/run-043 |
| Tenant | tenant-test-042 | tenant-test-043 |
| Customer | H1-042 | H1-043 |
| Show/seat | S-042/A12 | S-043/A12 |
| Order namespace | O-042-* | O-043-* |
| API host port | Được cấp động | Được cấp động |
| Browser session | Context-042 | Context-043 |
| Payment reference | PAY-042-001 | PAY-043-001 |
| Correlation ID | corr-042 | corr-043 |

Hai run có thể dùng chung một image ứng dụng hoặc một dependency read-only, nhưng các tài nguyên có trạng thái cần được phân tách.

### 14.3. Trình tự

1. Cấp execution ID và namespace.
2. Tạo file root riêng.
3. Tạo tenant, account, show, seat và fixture.
4. Khởi động service với port mapping riêng.
5. Kiểm tra health/readiness và endpoint.
6. Mở browser context riêng, đăng nhập bằng account của run.
7. Thực hiện giữ ghế và ghi request/correlation ID.
8. Xác minh order/hold chỉ nằm trong namespace của run.
9. Thu log, screenshot và report vào file root riêng.
10. Cleanup tài nguyên thuộc run và xác minh không còn hold/order tạm.

### 14.4. Kết quả cần quan sát

- RUN-042 không đọc/ghi dữ liệu của RUN-043.
- File của hai run không bị ghi đè.
- Request đi tới đúng service/port.
- Session không dùng chung cookie hoặc token.
- Cleanup của một run không ảnh hưởng run còn lại.
- Nếu một run fail, run kia vẫn có thể hoàn tất.

Nếu cả hai run cùng dùng một ghế global trong cùng show, tenant namespace riêng có thể chưa đủ vì inventory có thể là tài nguyên chia sẻ. Khi đó cần thiết kế test data khác nhau hoặc chủ động kiểm tra contention theo một kịch bản concurrency riêng.

## 15. Cô lập không được làm mất mục tiêu kiểm thử tích hợp

Một sai lầm là mock mọi dependency để test luôn ổn định. Điều đó có thể khiến test không còn kiểm tra tương tác thật.

Hãy phân biệt:
- **Isolation boundary:** phần tài nguyên cần ngăn test can thiệp ngoài ý muốn.
- **Integration boundary:** ranh giới cần được kiểm tra để chứng minh hai thành phần phối hợp đúng.

Ví dụ:
- Unit test booking policy có thể mock database và payment.
- Integration test booking repository cần database test thật hoặc engine tương đương.
- Contract test payment callback cần xác minh schema/semantics.
- End-to-end test cần payment sandbox hoặc dependency đại diện phù hợp.

Cô lập có nghĩa kiểm soát điều kiện và ownership, không có nghĩa cắt bỏ mọi dependency.

### 15.1. Chọn độ cô lập theo loại test

| Loại test | Cách cô lập thường phù hợp |
|---|---|
| Unit | Dependency mock/stub, không dùng file/network thật trừ khi mục tiêu yêu cầu. |
| Component | Database/queue test riêng hoặc fixture cô lập. |
| Integration | Dependency thật trong môi trường test riêng, dữ liệu/port/account có namespace. |
| System | Môi trường tích hợp đại diện, endpoint và dữ liệu được kiểm soát. |
| Acceptance/UAT | Account và dữ liệu theo vai trò, tenant và quy trình; không dùng dữ liệu thật ngoài chính sách. |
| Performance | Dataset, load generator, endpoint và quota được kiểm soát; tránh tranh chấp với test khác. |

## 16. An toàn khi cô lập môi trường

Môi trường test vẫn có thể chứa dữ liệu nhạy cảm, secret và kết nối tới hệ thống thật. Cần áp dụng ranh giới an toàn ngay từ thiết kế.

### 16.1. Secret và credential

- Lấy secret từ secret manager hoặc cơ chế được phê duyệt.
- Không commit secret vào repository hoặc fixture.
- Không in token/password vào log.
- Dùng credential riêng theo môi trường và scope tối thiểu.
- Thu hồi credential khi không còn cần.
- Không dùng chung credential production cho test.

### 16.2. Network boundary

- Chỉ cho phép endpoint cần thiết.
- Hạn chế outbound traffic khi phù hợp.
- Không gửi email/SMS thật từ test mặc định.
- Dùng sink/mock hoặc recipient test được kiểm soát.
- Kiểm tra endpoint và credential trước thao tác có side effect.
- Theo dõi quota và rate limit của sandbox.

### 16.3. Dữ liệu và artifact

- Không đưa dữ liệu cá nhân thật vào artifact nếu không được phép.
- Mask token, email, số điện thoại và thông tin thanh toán.
- Giới hạn quyền truy cập log/screenshot.
- Có retention và xóa an toàn theo chính sách.
- Giữ evidence cần điều tra với owner và thời hạn.

Cô lập không phải là cơ chế thay thế chính sách bảo mật hoặc quyền riêng tư. Nó là một lớp kiểm soát kỹ thuật giúp thực thi chính sách đó.

## 17. Chẩn đoán lỗi môi trường và test interference

Khi test fail, cần xác định failure thuộc sản phẩm, test hay môi trường.

| Dấu hiệu | Khả năng cần điều tra | Bằng chứng |
|---|---|---|
| Address/port already in use | Process khác đang chiếm port | Port mapping, PID/container owner |
| File not found | Setup chưa tạo file hoặc path sai | Execution root, setup log, file manifest |
| Unexpected record exists | Dữ liệu cũ hoặc run khác ghi | Namespace, createdAt, owner/run ID |
| Login state changed | Account/session dùng chung | User ID, role, session ID, audit log |
| Test chỉ fail khi chạy song song | Shared resource/race condition | Execution timeline, correlation ID, resource map |
| Service health timeout | Dependency hoặc readiness chưa đạt | Health log, dependency status, startup output |
| Result khác giữa hai môi trường | Config/data/version không giống | Build, config, feature flag, environment metadata |

### 17.1. Quy trình triage

1. Giữ lại execution metadata và evidence.
2. Kiểm tra build, config, endpoint và dependency.
3. Xác minh ownership của file, data, process, port và account.
4. So sánh chạy riêng với chạy song song.
5. Kiểm tra setup/cleanup và tài nguyên còn sót.
6. Tái hiện trong namespace mới nếu có thể.
7. Kết luận rõ: product defect, test defect, environment issue hoặc chưa đủ bằng chứng.

Không thay đổi nhiều yếu tố cùng lúc khi tái hiện vì sẽ khó xác định nguyên nhân.

## 18. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Dùng chung thư mục artifact | File bị ghi đè hoặc đọc nhầm. | Root riêng theo execution. |
| Dùng chung record dữ liệu có trạng thái | Test can thiệp nhau. | Namespace/fixture/tenant riêng. |
| Xóa dữ liệu rộng để cleanup | Có thể phá dữ liệu của run khác. | Cleanup theo ownership và allowlist. |
| Dùng một port cố định cho mọi run | Xung đột hoặc gửi request nhầm service. | Port động và process ownership. |
| Kiểm tra port rảnh rồi bind sau | Race giữa check và bind. | Để hệ thống/framework cấp port khi bind. |
| Dùng chung account admin | Test quyền bị pass giả, audit khó hiểu. | Actor riêng theo role; setup account tách biệt. |
| Chia sẻ cookie/token | Lẫn session và danh tính. | Browser context và token riêng. |
| Giả định rollback DB hoàn tác mọi thứ | Email/message/payment vẫn tồn tại. | Sandbox/mock, compensation và evidence. |
| Mock mọi dependency | Bỏ sót lỗi tích hợp. | Chọn boundary theo mục tiêu test. |
| Cleanup chỉ chạy khi pass | Tài nguyên rác sau failure/timeout. | Teardown trong mọi đường kết thúc và TTL. |
| Chỉ xem tên môi trường | Có thể gọi nhầm production endpoint. | Xác minh URL, credential và network policy. |
| Coi fail khi chạy song song là flaky | Bỏ sót race/defect thật. | Điều tra resource ownership và concurrency. |

## 19. Bài tập thực hành

### Tình huống

Một pipeline chạy 20 test đặt vé song song. Các failure được ghi nhận:
- Một số test báo ghế đã được giữ dù fixture nói ghế AVAILABLE.
- Screenshot của test này xuất hiện trong report của test khác.
- Một service thỉnh thoảng không khởi động do port đang được sử dụng.
- Test kiểm tra khách không có quyền xem đơn lại pass khi chạy bằng tài khoản admin dùng chung.
- Sau khi pipeline bị hủy, nhiều hold và file tạm còn tồn tại.

**Yêu cầu:**
1. Phân loại từng failure theo tài nguyên bị xung đột.
2. Đề xuất namespace/ownership cho file, dữ liệu, port và account.
3. Thiết kế setup/verify/teardown cho một execution.
4. Chọn cách cô lập database và payment dependency phù hợp.
5. Nêu bằng chứng để phân biệt product defect với environment interference.
6. Đề xuất cách thu hồi tài nguyên khi pipeline bị hủy.

### Gợi ý lời giải

| Failure | Tài nguyên/vấn đề | Biện pháp |
|---|---|---|
| Ghế đã được giữ | Dữ liệu/seat state dùng chung hoặc fixture không reset | Namespace dữ liệu hoặc seat riêng; verify state trước test; contention test riêng. |
| Screenshot lẫn nhau | File root/name dùng chung | Thư mục riêng theo execution và tên file có run ID. |
| Port đang sử dụng | Port cố định/process cũ | Port cấp động, label process/container và readiness check. |
| Test quyền pass giả | Account/role dùng chung | Account CUSTOMER riêng; setup admin tách khỏi test actor; session riêng. |
| Hold/file còn sót | Teardown không chạy khi cancel | Cleanup hook, TTL, owner metadata và garbage collector có giới hạn. |

Một execution nên có ID riêng, cấp tài nguyên, xác minh setup, chạy test, thu evidence, cleanup và xác minh cleanup. Payment sandbox nên dùng reference riêng; chỉ mock nếu mục tiêu test không phải kiểm tra integration thật.

Để phân biệt defect, chạy lại với fixture/namespace mới, xác minh build và endpoint, so sánh execution độc lập/song song và đối chiếu log có correlation ID. Nếu lỗi chỉ xảy ra do hai test tranh cùng tài nguyên dùng chung, đó là vấn đề cô lập/test setup; nếu hai request độc lập vẫn vi phạm invariant sản phẩm, có thể là defect concurrency cần ghi nhận.

## 20. Mẫu isolation record và checklist

### 20.1. Mẫu record

~~~yaml
executionId: RUN-042
environment: booking-test
owner: pipeline-booking
resources:
  fileRoot: artifacts/run-042
  dataNamespace: tenant-test-042
  accountAliases:
    - CUSTOMER-RUN042
    - SUPPORT-RUN042
  service:
    containerLabel: run-042-booking
    hostPort: dynamic
    endpointSource: allocated-service-url
  dependencies:
    payment: sandbox
    email: test-sink
lifecycle:
  setupVerified: true
  cleanupPolicy: owned-resources-only
  retentionUntil: configured-policy
evidence:
  logRoot: artifacts/run-042/logs
  correlationPrefix: corr-042
~~~

Đây là ví dụ minh họa, không phải schema bắt buộc. Không lưu password, token hoặc secret trực tiếp trong record.

### 20.2. Checklist

**Ownership và namespace**
- [ ] Mỗi execution có ID và owner?
- [ ] File, data, cache, queue và artifact có namespace phù hợp?
- [ ] Account, session và token được phân tách theo role/mục đích?
- [ ] Process/container và port mapping có thể nhận diện owner?

**Setup và thực thi**
- [ ] Fixture được tạo và xác minh trước khi chạy?
- [ ] Endpoint, build, config và dependency được ghi?
- [ ] Readiness được kiểm tra thay vì chỉ kiểm tra port mở?
- [ ] Test song song không dùng chung resource có trạng thái ngoài ý muốn?
- [ ] External side effect dùng sandbox/mock/sink phù hợp?

**Cleanup và an toàn**
- [ ] Teardown chạy cả khi fail, timeout hoặc cancel?
- [ ] Cleanup chỉ tác động tài nguyên thuộc run?
- [ ] Có TTL/retention và owner cho resource còn lại?
- [ ] Secret và dữ liệu nhạy cảm không xuất hiện trong log/artifact?
- [ ] Có bằng chứng xác minh cleanup?

**Tái hiện và kết luận**
- [ ] Execution metadata và correlation ID được lưu?
- [ ] Có thể chạy độc lập để đối chiếu?
- [ ] Failure do product/test/environment được phân loại dựa trên bằng chứng?
- [ ] Mức cô lập không làm mất integration boundary cần kiểm tra?

## 21. Ghi nhớ

Cô lập giúp test kiểm tra sản phẩm trong điều kiện có thể kiểm soát và không can thiệp lẫn nhau. Hãy xác định ownership và namespace cho **tệp, dữ liệu, cổng/process, tài khoản/session và dependency**. Setup phải tạo đúng trạng thái; test phải xác minh trạng thái đó; teardown phải chỉ thu hồi tài nguyên của execution và vẫn chạy khi failure hoặc pipeline bị hủy.

Cô lập không có nghĩa mock mọi thứ hoặc tạo một máy chủ riêng cho từng test. Chọn ranh giới theo mục tiêu: dùng mock cho dependency không thuộc phạm vi, sandbox cho tích hợp bên ngoài, database/tenant/fixture riêng cho dữ liệu có trạng thái, port động cho service song song và actor riêng cho kiểm tra quyền. Giữ lại build, config, execution ID, correlation ID và evidence để giải thích kết quả.

Trước khi chạy một suite, hãy hỏi: **“Test này sở hữu những tài nguyên nào, tài nguyên nào đang dùng chung, điều gì ngăn nó tác động tới run khác hoặc production, và ai sẽ thu hồi mọi thứ khi test kết thúc bất thường?”**
