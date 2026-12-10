# Thiết kế tình huống bảo mật từ mối đe dọa và ranh giới tin cậy

Trong **VALIDATION_TESTING_TEST_DESIGN**, kiểm thử bảo mật cần bắt đầu từ cách hệ thống xử lý dữ liệu, danh tính và quyền qua các ranh giới tin cậy. Một endpoint có thể hoạt động đúng với request thông thường nhưng vẫn có thể để lộ dữ liệu, chấp nhận thay đổi trái phép hoặc tạo side effect khi đầu vào đến từ một chủ thể không đáng tin cậy. Nếu chỉ lập test theo danh sách chức năng, nhóm dễ bỏ sót những đường đi mà kẻ tấn công hoặc một thành phần bị xâm phạm có thể lợi dụng.

Tình huống bảo mật (security test scenario) mô tả một tài sản cần bảo vệ, một tác nhân hoặc điều kiện đe dọa, đường đi qua hệ thống, điểm kiểm soát và kết quả mong đợi. Ranh giới tin cậy (trust boundary) là nơi dữ liệu, danh tính hoặc quyền kiểm soát đi từ vùng có mức tin cậy này sang vùng khác. Mỗi lần vượt ranh giới cần có giả định và kiểm soát rõ ràng: xác thực, phân quyền, xác thực dữ liệu, kiểm tra chữ ký, giới hạn tài nguyên, mã hóa hoặc ghi nhận kiểm toán.

Thiết kế test từ mối đe dọa giúp biến rủi ro thành các trường hợp có đầu vào, điều kiện, thao tác và expected result cụ thể. Test cần chứng minh cả hành vi được phép lẫn hành vi bị từ chối, đồng thời xác minh không có rò rỉ dữ liệu hoặc side effect ngoài ý muốn.

Sau bài học, người học có thể:

- Xác định tài sản, tác nhân, bề mặt tấn công và ranh giới tin cậy.
- Vẽ luồng dữ liệu và đánh dấu nơi dữ liệu hoặc quyền đi qua ranh giới.
- Chuyển mối đe dọa thành tình huống kiểm thử có thể thực hiện và quan sát.
- Dùng STRIDE hoặc cách phân loại tương đương để tìm nhóm mối đe dọa.
- Xác định kiểm soát bảo mật và expected result cho từng tình huống.
- Thiết kế test cho xác thực, phân quyền, toàn vẹn dữ liệu, bí mật, audit và tính sẵn sàng.
- Kiểm tra đầu vào từ người dùng, webhook, file, queue và dịch vụ bên ngoài.
- Ưu tiên tình huống theo tác động, khả năng xảy ra và mức phơi nhiễm.
- Tạo ma trận truy vết từ tài sản và mối đe dọa tới yêu cầu, test và bằng chứng.

## 1. Bắt đầu từ tài sản và tác động cần ngăn chặn

Không phải mọi endpoint hoặc dữ liệu đều có mức rủi ro như nhau. Trước khi viết test, xác định hệ thống cần bảo vệ điều gì và hậu quả nếu tài sản bị lộ, sửa, mất hoặc không thể truy cập.

### Nhóm tài sản thường gặp

- Dữ liệu cá nhân, hồ sơ khách hàng và thông tin định danh.
- Dữ liệu tài chính, giao dịch, số dư và hóa đơn.
- Thông tin xác thực, token, khóa API và bí mật cấu hình.
- Dữ liệu nghiệp vụ độc quyền, báo cáo và tài liệu nội bộ.
- Quyền quản trị, cấu hình tenant và chính sách truy cập.
- Tệp tải lên, bản sao lưu, log và dữ liệu telemetry.
- Tính liên tục của dịch vụ và khả năng xử lý giao dịch.

### Đánh giá tác động

Xem xét ít nhất ba khía cạnh:

| Khía cạnh | Câu hỏi | Ví dụ |
|---|---|---|
| Confidentiality | Ai có thể đọc dữ liệu? | Lộ hồ sơ khách hàng hoặc token |
| Integrity | Ai có thể thay đổi dữ liệu? | Sửa số tiền, chủ sở hữu hoặc trạng thái |
| Availability | Hệ thống có thể tiếp tục phục vụ không? | Tài nguyên bị tiêu thụ quá mức |

Một số hệ thống cần xem thêm tính xác thực, khả năng truy vết và trách nhiệm giải trình. Ví dụ, hệ thống phê duyệt tài chính cần biết ai đã phê duyệt và bằng chứng đó có thể được kiểm tra lại hay không.

### Phân loại dữ liệu

Ghi rõ:

- Dữ liệu công khai.
- Dữ liệu nội bộ.
- Dữ liệu mật.
- Dữ liệu cá nhân hoặc dữ liệu nhạy cảm.
- Bí mật xác thực hoặc khóa mật mã.

Phân loại này ảnh hưởng đến expected result. Một endpoint có thể trả một phần hồ sơ cho nhân viên hỗ trợ nhưng phải che các trường nhạy cảm; test cần kiểm tra đúng mức hiển thị.

## 2. Xác định tác nhân và năng lực của họ

Tác nhân (actor) là chủ thể có thể tương tác với hệ thống. Không chỉ xem người dùng cuối là tác nhân; các service account, đối tác, worker và thành phần nội bộ cũng có thể gửi dữ liệu hoặc yêu cầu.

### Các loại tác nhân

- Người dùng chưa xác thực.
- Người dùng đã xác thực với vai trò thông thường.
- Quản trị viên trong một phạm vi nhất định.
- Người dùng thuộc tenant khác.
- Đối tác hoặc nhà cung cấp bên ngoài.
- Service account hoặc workload identity.
- Worker xử lý queue hoặc tác vụ nền.
- Thành phần nội bộ có quyền cao.
- Tác nhân đã có quyền hợp lệ nhưng cố sử dụng quyền vượt mục đích.

### Mô tả năng lực và giới hạn

Với mỗi actor, ghi:

- Danh tính hoặc cách xác thực.
- Vai trò và quyền được cấp.
- Tài nguyên nằm trong phạm vi.
- Kênh có thể truy cập.
- Dữ liệu đầu vào có thể gửi.
- Tốc độ hoặc số lượng thao tác có thể thực hiện.
- Bí mật hoặc thông tin mà actor có thể biết hợp lệ.

Không giả định một actor có toàn quyền chỉ vì họ có quyền truy cập mạng nội bộ. Ranh giới tin cậy cần dựa trên danh tính, xác thực và chính sách thực tế.

### Ví dụ actor

| Actor | Năng lực hợp lệ | Rủi ro cần kiểm tra |
|---|---|---|
| CUSTOMER | Đọc và sửa một phần hồ sơ của mình | Truy cập hồ sơ người khác |
| SUPPORT | Xem dữ liệu hạn chế theo case | Xem trường nhạy cảm ngoài nhiệm vụ |
| ORG_ADMIN | Quản lý người dùng trong tổ chức | Thay đổi người dùng tenant khác |
| PARTNER_API | Gửi callback đã ký | Callback giả hoặc phát lại |
| BACKGROUND_WORKER | Xử lý message được giao | Message độc hại hoặc sai tenant |

## 3. Vẽ luồng dữ liệu và ranh giới tin cậy

Luồng dữ liệu (data flow) cho biết dữ liệu đến từ đâu, đi qua thành phần nào, được lưu ở đâu và được gửi tới đâu. Ranh giới tin cậy thường nằm giữa client và server, giữa tenant, giữa service nội bộ và đối tác, hoặc giữa ứng dụng và vùng lưu trữ.

### Thành phần cần thể hiện

- External entity: người dùng, đối tác, nhà cung cấp.
- Process: API, service, worker, parser hoặc scheduler.
- Data store: database, cache, object storage, queue.
- Data flow: request, response, event, file hoặc credential.
- Trust boundary: nơi thay đổi vùng tin cậy hoặc quyền kiểm soát.

### Ví dụ luồng upload tệp

~~~text
Browser / User
    |
    | file + metadata
    v
[Trust boundary: public API]
    |
    v
Upload API -> Validation -> Object Storage
                    |
                    v
                Scan Worker
                    |
                    v
              Document Service
                    |
                    v
              Internal Database
~~~

Các điểm cần đặt câu hỏi:

- API có xác thực người tải lên không?
- Người dùng có quyền ghi vào đúng thư mục hoặc tenant không?
- Metadata có được kiểm tra độc lập với tên file không?
- Worker có kiểm tra nguồn và trạng thái file trước khi xử lý không?
- Tệp có được xem là đáng tin cậy trước khi hoàn tất kiểm tra không?
- Document Service có kiểm tra quyền trước khi trả nội dung không?

### Trust boundary không chỉ là network boundary

Ranh giới tin cậy có thể xuất hiện:

- Khi dữ liệu đi từ browser vào backend.
- Khi service nhận message từ queue.
- Khi một service gọi service khác bằng service identity.
- Khi người dùng đổi tenant hoặc workspace.
- Khi dữ liệu được đọc từ cache hoặc search index.
- Khi file được chuyển từ vùng quarantine sang vùng đã kiểm tra.
- Khi quyền từ người dùng được chuyển thành quyền của worker.

Một service nội bộ vẫn có thể nhận dữ liệu không đáng tin cậy từ upstream. Vị trí trong mạng không tự làm dữ liệu trở nên an toàn.

## 4. Xác định giả định tin cậy tại mỗi ranh giới

Mỗi ranh giới cần có giả định rõ ràng. Test bảo mật kiểm tra giả định đó có được thực thi hay không.

### Các câu hỏi cho từng ranh giới

- Danh tính của bên gửi được xác minh bằng cách nào?
- Quyền được kiểm tra ở phía nào?
- Dữ liệu được kiểm tra kiểu, kích thước và ngữ nghĩa ở đâu?
- Chữ ký, token hoặc chứng thư được xác minh thế nào?
- Có thể phát lại request hoặc message không?
- Có giới hạn tốc độ, kích thước và concurrency không?
- Dữ liệu nhạy cảm được mã hóa hoặc che giấu ra sao?
- Lỗi được ghi log thế nào mà không lộ bí mật?
- Bên nhận xử lý dữ liệu không hợp lệ như thế nào?

### Bảng trust boundary

| Ranh giới | Dữ liệu đi qua | Giả định cần kiểm tra |
|---|---|---|
| Browser → API | Request, token, file | Xác thực, phân quyền, validation |
| Partner → Webhook | Callback, signature, event ID | Chữ ký, freshness, replay protection |
| API → Database | Query và thay đổi dữ liệu | Parameterization, tenant scope, transaction |
| Queue → Worker | Message và metadata | Producer identity, schema, authorization |
| Service A → Service B | Token service, payload | Workload identity, audience và permission |
| Quarantine → Document Store | File đã xử lý | Kết quả scan, loại file và trạng thái cho phép |

### Không tin cậy dữ liệu chỉ vì nó đến từ service nội bộ

Một worker có thể nhận message do hệ thống khác phát, nhưng payload vẫn cần kiểm tra. Nếu message chứa tenantId, actorId hoặc resourceId, consumer phải xác minh các giá trị đó phù hợp với quyền và ngữ cảnh được tin cậy.

## 5. Dùng STRIDE để tìm mối đe dọa

STRIDE là cách phân loại mối đe dọa theo sáu nhóm. Nó giúp nhóm đặt câu hỏi có hệ thống khi xem một thành phần hoặc luồng dữ liệu.

| Nhóm | Ý nghĩa | Câu hỏi kiểm thử |
|---|---|---|
| Spoofing | Giả mạo danh tính | Hệ thống có chấp nhận danh tính hoặc token giả không? |
| Tampering | Thay đổi dữ liệu trái phép | Dữ liệu hoặc message có thể bị sửa mà không phát hiện không? |
| Repudiation | Phủ nhận hành động | Có đủ audit evidence để xác định ai đã thực hiện không? |
| Information Disclosure | Tiết lộ thông tin | Response, log hoặc file có lộ dữ liệu ngoài quyền không? |
| Denial of Service | Từ chối dịch vụ | Một đầu vào hoặc actor có thể tiêu thụ tài nguyên quá mức không? |
| Elevation of Privilege | Leo thang quyền | Actor có thể thực hiện hành động vượt quyền được cấp không? |

### Spoofing

Tình huống kiểm thử:

- Token hết hạn hoặc chữ ký không hợp lệ bị từ chối.
- Token có audience hoặc issuer không đúng không được chấp nhận.
- Service account không thể mạo danh service khác.
- Webhook không có chữ ký hợp lệ không tạo thay đổi dữ liệu.

Expected: không xác lập danh tính giả, không tạo side effect và ghi nhận sự kiện bảo mật theo chính sách.

### Tampering

Tình huống kiểm thử:

- Thay tenantId hoặc ownerId trong request.
- Sửa trường trạng thái do server quản lý.
- Thay payload sau khi ký.
- Gửi message có schema hoặc version không hợp lệ.
- Thay đổi file sau khi checksum hoặc scan được ghi nhận.

Expected: dữ liệu bị từ chối hoặc phát hiện sai lệch; không có cập nhật trái phép.

### Repudiation

Tình huống kiểm thử:

- Hành động nhạy cảm phải có actor ID và correlation ID.
- Thay đổi quyền cần audit record.
- Sự kiện phê duyệt cần ghi nhận người thực hiện và thời điểm.
- Audit log không thể bị người dùng thông thường sửa hoặc xóa.

Expected: có bằng chứng đủ để truy vết hành động theo yêu cầu; không ghi nhận sai actor hoặc thiếu thông tin thiết yếu.

### Information Disclosure

Tình huống kiểm thử:

- User không đọc được dữ liệu tenant khác.
- Error response không trả stack trace hoặc secret.
- Log không ghi token hoặc thông tin xác thực.
- File export chỉ chứa bản ghi trong scope.
- Trường nhạy cảm được che theo vai trò.

Expected: chỉ dữ liệu được phép xuất hiện ở response, log và artifact.

### Denial of Service

Tình huống kiểm thử:

- Payload vượt giới hạn bị từ chối sớm.
- Request lặp bị giới hạn theo policy.
- Tác vụ tốn tài nguyên có deadline và concurrency cap.
- Parser có giới hạn kích thước và độ sâu.
- Retry không tạo vòng lặp vô hạn.

Expected: tài nguyên được bảo vệ và dịch vụ vẫn xử lý được lưu lượng hợp lệ trong giới hạn đã xác định.

### Elevation of Privilege

Tình huống kiểm thử:

- User thường gọi trực tiếp API quản trị.
- Service account có scope hẹp thử gọi chức năng ngoài scope.
- Worker nhận message chứa tenant hoặc actor khác.
- Quyền đã thu hồi không còn được dùng qua session cũ theo chính sách.

Expected: hành động vượt quyền bị từ chối ở server boundary, không chỉ bị ẩn trên giao diện.

## 6. Chuyển mối đe dọa thành security test scenario

Một mối đe dọa ở mức khái niệm cần được chuyển thành test có thể chạy và có kết quả quan sát được.

### Cấu trúc tình huống

Một scenario nên ghi:

1. Asset cần bảo vệ.
2. Actor và năng lực.
3. Trust boundary bị đi qua.
4. Điều kiện hoặc điểm yếu giả định.
5. Hành động hoặc dữ liệu đầu vào.
6. Kiểm soát cần được kích hoạt.
7. Expected result và side effect bị cấm.
8. Bằng chứng cần thu thập.

### Ví dụ

**Threat:** người dùng thuộc tenant A cố đọc hóa đơn của tenant B.

| Trường | Nội dung |
|---|---|
| Asset | Nội dung hóa đơn và dữ liệu tài chính |
| Actor | CUSTOMER-A đã xác thực |
| Trust boundary | Browser/API và API/Database |
| Entry point | GET invoice theo ID |
| Threat category | Information Disclosure, Elevation of Privilege |
| Control | Object-level authorization và tenant scope |
| Input | Invoice ID thuộc tenant B |
| Expected | Từ chối theo API contract; không lộ nội dung |
| Forbidden effect | Không tạo audit event sai actor, không thay đổi dữ liệu |
| Evidence | Request, response, principal, tenant IDs đã làm sạch, audit record |

### Phân biệt threat, vulnerability và test case

- Threat mô tả điều có thể gây hại.
- Vulnerability là điểm yếu có thể cho phép threat thành hiện thực.
- Test case là cách kiểm tra hệ thống có chống được tình huống đó hay không.

Không cần khẳng định đã tồn tại vulnerability mới viết test. Test có thể xác minh một kiểm soát phòng ngừa đang hoạt động.

## 7. Xác định security requirement và expected result

Một test bảo mật cần expected cụ thể. “An toàn” hoặc “không bị tấn công” không phải expected có thể kiểm tra.

### Các loại kiểm soát

- Authentication: xác minh danh tính.
- Authorization: xác minh quyền trên hành động và tài nguyên.
- Input validation: xác minh kiểu, định dạng, kích thước và quan hệ dữ liệu.
- Integrity: xác minh chữ ký, checksum, version hoặc transaction.
- Confidentiality: mã hóa, che dữ liệu và giới hạn phạm vi đọc.
- Auditability: ghi nhận actor, action, resource, time và outcome.
- Availability: giới hạn tài nguyên, rate và concurrency.
- Recovery: xử lý lỗi, rollback, retry và phục hồi an toàn.

### Expected cho một request bị từ chối

Không chỉ kiểm tra mã HTTP. Xác minh:

- Quyết định là DENY theo policy.
- Response theo API contract.
- Không trả nội dung hoặc trường nhạy cảm.
- Không tạo hoặc sửa bản ghi.
- Không phát message nghiệp vụ.
- Không gọi gateway có tác động.
- Có audit/security event nếu chính sách yêu cầu.

### Expected cho một request được phép

Kiểm tra:

- Danh tính và scope được xác minh.
- Chỉ hành động được cấp được thực hiện.
- Chỉ trường và tài nguyên trong phạm vi bị thay đổi.
- Audit record có actor và resource chính xác.
- Không mở rộng quyền ngoài yêu cầu.

### Bằng chứng phải tương ứng với kiểm soát

Nếu kiểm soát là tenant isolation, bằng chứng cần cho thấy dữ liệu tenant khác không xuất hiện. Nếu kiểm soát là audit, cần kiểm tra record được ghi và có các trường bắt buộc. Một HTTP 403 đơn lẻ không chứng minh mọi yêu cầu bảo mật đã được đáp ứng.

## 8. Kiểm thử dữ liệu không đáng tin cậy qua boundary

Dữ liệu đi qua ranh giới cần được kiểm tra trước khi dùng trong truy vấn, lệnh, template, đường dẫn hoặc xử lý file.

### Request và API input

Test:

- Thiếu trường bắt buộc.
- Sai kiểu hoặc enum.
- Giá trị vượt giới hạn.
- Trường không được client phép sửa.
- Tham chiếu tài nguyên ngoài scope.
- Header hoặc claim không đáng tin cậy.

Expected: validation và authorization được thực hiện phía server; dữ liệu không hợp lệ không tạo side effect.

### File upload

Test:

- Loại file không được hỗ trợ.
- Kích thước vượt giới hạn.
- Metadata không khớp nội dung.
- Tệp bị cắt hoặc hỏng.
- Tên file chứa đường dẫn hoặc ký tự đặc biệt.
- Tệp chưa qua scan bị truy cập như tài liệu đã duyệt.

Expected: file được từ chối, cách ly hoặc xử lý theo policy; không thực thi hay phân phối nội dung chưa được xác nhận.

### Webhook và callback

Test:

- Chữ ký thiếu hoặc sai.
- Timestamp ngoài cửa sổ chấp nhận.
- Event ID đã xử lý.
- Payload thuộc merchant hoặc tenant khác.
- Event đến sai thứ tự.
- Body bị thay đổi sau khi ký.

Expected: chỉ callback hợp lệ được xử lý; replay và payload sai không tạo tác động trùng hoặc trái phạm vi.

### Message queue

Test:

- Message không có producer identity hợp lệ.
- Schema version không hỗ trợ.
- Tenant context không khớp.
- Message bị gửi lặp.
- Payload sai kích thước hoặc thiếu trường.

Expected: consumer xác thực nguồn và dữ liệu, xử lý lỗi theo retry/DLQ policy và không thực hiện side effect trái phép.

## 9. Kiểm thử xác thực, phân quyền và danh tính dịch vụ

Xác thực và phân quyền là các kiểm soát tại trust boundary quan trọng nhất của nhiều API.

### Authentication

Kiểm tra:

- Token thiếu, sai chữ ký hoặc hết hạn.
- Issuer, audience hoặc scope không đúng.
- Credential bị thu hồi.
- Session cũ sau logout.
- Refresh token không hợp lệ.
- Service identity không được tin cậy.

Expected: danh tính không hợp lệ không được thiết lập và không có dữ liệu nhạy cảm được trả về.

### Authorization

Kiểm tra:

- Vai trò đúng nhưng tài nguyên ngoài scope.
- Quyền bị thu hồi.
- Thao tác vượt vai trò.
- Trường nhạy cảm không được phép đọc/sửa.
- User thay ID tài nguyên trong path, query hoặc body.
- Service account dùng quyền vượt scope.

Expected: quyết định được thực hiện ở phía server, không dựa vào client.

### Service-to-service trust

Với lời gọi giữa các service, xác minh:

- Workload identity đúng.
- Token có audience phù hợp.
- Scope hoặc permission tối thiểu.
- Không dùng chung credential có quyền rộng nếu không cần.
- Service nhận request vẫn kiểm tra quyền trên tài nguyên.

Không coi request nội bộ là đáng tin cậy tuyệt đối chỉ vì nó đến từ mạng private.

## 10. Kiểm thử bí mật, mã hóa và rò rỉ thông tin

Bí mật có thể bị lộ qua nhiều đường khác ngoài response chính.

### Nơi cần kiểm tra

- Response body và header.
- Log ứng dụng và log gateway.
- Trace và span attributes.
- Error message và stack trace.
- File export và artifact.
- Cache key hoặc cache value.
- URL query và redirect.
- Message queue và dead-letter record.

### Kiểm soát dữ liệu

Test có thể xác minh:

- Token hoặc password không xuất hiện trong log.
- Dữ liệu nhạy cảm chỉ được trả cho vai trò phù hợp.
- Trường nhạy cảm được mask khi cần.
- Transport dùng cấu hình bảo vệ theo policy.
- Dữ liệu lưu trữ được mã hóa theo yêu cầu.
- Khóa hoặc secret không được trả qua endpoint cấu hình.

### Không kiểm tra mã hóa bằng cách chỉ nhìn chuỗi khác nhau

Một giá trị đã mã hóa có thể khác plaintext nhưng vẫn dùng cấu hình yếu hoặc sai key management. Test ở cấp ứng dụng nên xác minh cấu hình và hành vi theo contract; kiểm tra chuyên sâu về thuật toán, key rotation và hạ tầng cần lớp kiểm thử phù hợp.

### Error handling

Khi có lỗi, response nên cung cấp thông tin đủ để xử lý nhưng không làm lộ:

- Stack trace nội bộ.
- Đường dẫn máy chủ.
- Query hoặc cấu trúc database.
- Token, secret hoặc thông tin xác thực.
- Dữ liệu của người dùng khác.

## 11. Kiểm thử toàn vẹn, audit và khả năng truy vết

Toàn vẹn bảo đảm dữ liệu hoặc hành động không bị thay đổi trái phép. Audit giúp xác định ai đã làm gì, trên tài nguyên nào và khi nào.

### Toàn vẹn dữ liệu

Test:

- Client không thể sửa trường do server quản lý.
- Payload có chữ ký sai bị từ chối.
- Checksum không khớp được phát hiện.
- Version cũ không ghi đè cập nhật mới nếu optimistic locking được yêu cầu.
- Dữ liệu trong transaction được commit hoặc rollback theo quy tắc.

### Audit record

Với hành động nhạy cảm, xác minh:

- Actor hoặc service identity.
- Action.
- Resource ID và scope.
- Timestamp và timezone hoặc UTC.
- Correlation/request ID.
- Outcome: allow, deny, success hoặc failure.
- Reason code nếu policy yêu cầu.

### Audit không được trở thành kênh rò rỉ

Log cần đủ để điều tra nhưng không ghi credential hoặc payload nhạy cảm không cần thiết. Test có thể kiểm tra masking và quyền đọc audit.

### Repudiation và bằng chứng

Nếu nghiệp vụ yêu cầu không thể phủ nhận hành động, cần xác định cơ chế bằng chứng như audit log bảo vệ, chữ ký hoặc phê duyệt nhiều bước. Test xác minh record không bị thay đổi bởi actor không có quyền và có thể truy vấn theo policy.

## 12. Kiểm thử tính sẵn sàng và giới hạn tài nguyên

Một đầu vào hợp lệ có thể tiêu tốn tài nguyên quá mức nếu không có giới hạn. Kiểm thử availability cần dựa trên ngưỡng được đặc tả.

### Các giới hạn cần xem xét

- Request rate.
- Concurrent request.
- Payload size.
- File size và số lượng file.
- Độ sâu cấu trúc lồng.
- Số phần tử trong danh sách.
- Thời gian xử lý.
- Số lần retry.
- Queue depth và worker concurrency.

### Test tình huống

- Request vượt rate limit.
- Payload vượt kích thước tối đa.
- Nhiều request đồng thời trong giới hạn.
- Dependency chậm và retry được kích hoạt.
- Một tenant tiêu thụ tài nguyên vượt quota.
- Message lỗi lặp gây tăng queue backlog.

Expected: hệ thống áp dụng giới hạn đúng, trả phản hồi theo contract, không làm ảnh hưởng ngoài mức cho phép tới tenant khác và phục hồi được sau khi tải giảm.

### Không biến test availability thành gây tải không kiểm soát

Chọn môi trường, tải và giới hạn đã được phê duyệt. Ghi rõ số request, thời lượng, concurrency và ngưỡng dừng. Mục tiêu là xác minh kiểm soát, không tạo gián đoạn ngoài phạm vi thử nghiệm.

## 13. Ví dụ thực hành: webhook từ đối tác

Giả sử hệ thống nhận callback thanh toán từ đối tác. Callback có event ID, transaction ID, amount, merchant ID, timestamp và signature.

### Tài sản và ranh giới

- Asset: trạng thái thanh toán và dữ liệu giao dịch.
- Actor: đối tác thanh toán.
- Boundary: Internet/partner → public webhook API.
- Data store: payment database và event queue.
- Trust assumptions: chữ ký hợp lệ, event thuộc merchant được cấu hình và không bị replay.

### Tình huống kiểm thử

| Test ID | Đầu vào/điều kiện | Expected |
|---|---|---|
| TC-SEC-WH-01 | Chữ ký hợp lệ, event mới, đúng merchant | Xử lý theo payment contract |
| TC-SEC-WH-02 | Chữ ký thiếu hoặc sai | Từ chối; không đổi payment state |
| TC-SEC-WH-03 | Event ID đã xử lý | Không tạo side effect trùng |
| TC-SEC-WH-04 | Merchant ID không khớp | Từ chối; không cập nhật giao dịch |
| TC-SEC-WH-05 | Timestamp ngoài cửa sổ cho phép | Từ chối hoặc xử lý theo policy |
| TC-SEC-WH-06 | Payload thay đổi nhưng giữ signature cũ | Xác minh chữ ký thất bại |
| TC-SEC-WH-07 | Callback hợp lệ đến sai thứ tự | State machine xử lý theo quy tắc |

### Bằng chứng cần giữ

- Request đã làm sạch.
- Signature verification result.
- Event ID và correlation ID.
- Merchant/transaction mapping.
- Timestamp và clock source.
- Payment state trước/sau.
- Message được phát hoặc bị chặn.
- Audit/security event.

Test cần xác minh cả response và database/event side effect. Một webhook trả 401 nhưng vẫn cập nhật payment là lỗi nghiêm trọng.

## 14. Ví dụ thực hành: tải lên và xử lý tài liệu

Giả sử người dùng tải tài liệu lên, hệ thống lưu vào vùng quarantine, scan, rồi chuyển sang vùng tài liệu có thể đọc.

### Tài sản và boundary

- Asset: nội dung tài liệu và metadata.
- Actor: người dùng đã xác thực.
- Boundary 1: browser → upload API.
- Boundary 2: upload API → object storage.
- Boundary 3: queue → scan worker.
- Boundary 4: scan worker → document service.

### Tình huống kiểm thử

| Test ID | Tình huống | Expected |
|---|---|---|
| TC-SEC-FILE-01 | User tải file hợp lệ vào tenant của mình | File vào quarantine và được xử lý theo workflow |
| TC-SEC-FILE-02 | User tải vào resource thuộc tenant khác | Từ chối; không tạo object |
| TC-SEC-FILE-03 | File vượt size limit | Từ chối trước khi xử lý tốn tài nguyên |
| TC-SEC-FILE-04 | Metadata khai báo khác loại nội dung thực | Validation/scan phát hiện; không công bố file |
| TC-SEC-FILE-05 | Worker nhận message không có context hợp lệ | Không xử lý hoặc chuyển lỗi theo policy |
| TC-SEC-FILE-06 | File chưa scan được truy cập | Không trả nội dung |
| TC-SEC-FILE-07 | Người dùng khác đoán được object ID | Object-level authorization từ chối |

### Expected bảo mật

- File chưa được kiểm tra không thể tải xuống qua đường công khai.
- Object key không tự quyết định quyền truy cập.
- Worker xác minh message và trạng thái file.
- Tệp và metadata chỉ thuộc tenant được cấp.
- Log không chứa nội dung hoặc bí mật không cần thiết.

## 15. Ví dụ thực hành: ranh giới giữa các tenant

Giả sử một nền tảng đa tenant lưu hồ sơ khách hàng, hóa đơn và file export. Mỗi request có principal và tenant context.

### Tình huống

- User A thuộc tenant A.
- User B thuộc tenant B.
- A có quyền đọc hồ sơ trong tenant A.
- A thử thay resource ID, tenant ID hoặc filter để truy cập dữ liệu B.
- A khởi tạo export và thử dùng URL tải file trong context khác.

### Expected

- API chi tiết từ chối tài nguyên B.
- API danh sách chỉ trả dữ liệu A.
- Search, sort, pagination và count không làm lộ dữ liệu B.
- Update không thay owner hoặc tenant.
- Export không chứa bản ghi B.
- URL tải file có scope và thời hạn phù hợp.
- Audit ghi actor A và quyết định từ chối, không ghi nhầm thành công.

### Bằng chứng

- Principal và tenant context đã làm sạch.
- Request path/query/body.
- Resource ownership.
- Response body và metadata.
- Database state trước/sau.
- File export đã tạo nếu có.
- Audit record và correlation ID.

## 16. Ưu tiên tình huống theo rủi ro

Không thể kiểm tra mọi tổ hợp. Ưu tiên theo tác động nếu xảy ra, khả năng xảy ra, mức phơi nhiễm và độ khó phát hiện.

### Cách đánh giá

Có thể dùng thang điểm nội bộ:

\[
Risk = Impact \times Likelihood \times Exposure
\]

Đây là cách xếp hạng tương đối, không phải xác suất chính xác. Nhóm cần định nghĩa thang điểm và ngưỡng ưu tiên.

### Ví dụ ưu tiên

| Tình huống | Tác động | Ưu tiên gợi ý | Lý do |
|---|---|---|---|
| Đọc dữ liệu tenant khác | Cao | Rất cao | Rò rỉ dữ liệu nhiều chủ thể |
| Sửa trạng thái thanh toán trái phép | Rất cao | Rất cao | Tác động tài chính |
| Log chứa token | Cao | Cao | Có thể làm lộ credential |
| File upload vượt giới hạn | Trung bình/cao | Cao | Tài nguyên và xử lý file |
| Error message lộ tên class nội bộ | Thấp/trung bình | Theo policy | Cần xem mức thông tin và khả năng khai thác |

### Yếu tố tăng ưu tiên

- Endpoint public hoặc được đối tác gọi.
- Dữ liệu nhạy cảm hoặc hành động tài chính.
- Quyền quản trị hoặc service identity rộng.
- Nhiều tenant dùng chung hạ tầng.
- Có lịch sử incident hoặc thay đổi gần đây.
- Khó phát hiện hoặc khó phục hồi khi lỗi xảy ra.

### Không chỉ ưu tiên theo severity danh nghĩa

Một lỗi ít tác động đơn lẻ nhưng có thể lặp ở quy mô lớn hoặc vượt ranh giới tenant có thể cần ưu tiên cao hơn. Ghi rõ giả định và lý do xếp hạng để nhóm review.

## 17. Thiết kế bộ dữ liệu và môi trường cho security test

Test bảo mật cần dữ liệu đủ thực tế để kiểm tra policy nhưng không làm lộ thông tin thật.

### Dữ liệu giả lập

Tạo:

- Nhiều user với vai trò khác nhau.
- Ít nhất hai tenant khi kiểm tra isolation.
- Tài nguyên có owner và scope rõ.
- Token hoặc credential thử nghiệm.
- Message và webhook có chữ ký giả lập.
- File an toàn đại diện cho loại và kích thước cần kiểm tra.

Không dùng token production hoặc dữ liệu cá nhân thật trong test suite thông thường.

### Cô lập môi trường

- Dùng sandbox hoặc môi trường kiểm thử được kiểm soát.
- Tách secret và credential theo environment.
- Giới hạn network egress khi test file hoặc URL input.
- Không gửi email, thanh toán hoặc thông báo thật ngoài phạm vi.
- Dọn dữ liệu và artifact sau test.

### Kiểm tra quan sát

Đảm bảo test có thể thu thập:

- Quyết định allow/deny.
- Audit/security event.
- Trạng thái dữ liệu.
- Side effect.
- Metric hoặc log cần thiết.

Nếu test không thể quan sát kiểm soát đang được đánh giá, cần bổ sung bằng chứng ở boundary phù hợp.

## 18. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ test luồng chức năng hợp lệ | Bỏ sót threat và abuse case | Bắt đầu từ asset, actor và trust boundary |
| Xem mọi service nội bộ là đáng tin | Bỏ qua xác minh message và service identity | Xác minh dữ liệu tại từng boundary |
| Chỉ kiểm tra HTTP status | Bỏ sót rò rỉ hoặc side effect | Kiểm tra body, state, event và audit |
| Không tạo actor khác tenant | Bỏ sót lỗi cách ly | Dùng fixture đa user/tenant |
| Chỉ test UI | API vẫn có thể bị gọi trực tiếp | Kiểm tra server-side enforcement |
| Không phân loại dữ liệu | Expected che dữ liệu không rõ | Gắn sensitivity/classification cho asset |
| Chỉ ghi threat, không có expected | Không thể xác định pass/fail | Mô tả control, response và forbidden effects |
| Test bằng dữ liệu production không làm sạch | Rò rỉ thông tin | Dùng dữ liệu giả lập hoặc redacted |
| Bỏ qua audit | Không điều tra được hành động nhạy cảm | Kiểm tra actor, action, resource và outcome |
| Không kiểm tra tài nguyên | Bỏ sót DoS hoặc retry storm | Đặt ngưỡng size, rate, concurrency và deadline |
| Chạy test bảo mật ngoài phạm vi | Có thể ảnh hưởng hệ thống khác | Dùng môi trường và giới hạn được phê duyệt |
| Không truy vết threat tới test | Khó chứng minh coverage | Duy trì ma trận asset-threat-control-test |

## 19. Mẫu security scenario và ma trận truy vết

### Mẫu threat record

| Trường | Nội dung |
|---|---|
| Threat ID | Mã mối đe dọa |
| Asset | Tài sản cần bảo vệ |
| Actor | Chủ thể và năng lực |
| Entry point | API, file, queue, webhook hoặc service call |
| Trust boundary | Ranh giới bị đi qua |
| Threat category | STRIDE hoặc nhóm tương đương |
| Threat event | Hành động hoặc điều kiện đe dọa |
| Weakness assumption | Điểm yếu cần xác minh |
| Security control | Kiểm soát cần hoạt động |
| Impact | Hậu quả nếu xảy ra |
| Likelihood/exposure | Khả năng và mức phơi nhiễm |
| Evidence | Bằng chứng xác nhận |

### Mẫu security test case

~~~text
Test ID:
Threat ID:
Requirement / Security Control / Risk ID:
Tên tình huống:

Asset:
Actor:
- Identity:
- Role/permission:
- Tenant/scope:

Entry point:
Trust boundary:
Threat category:

Preconditions:
Initial state:
Input / request / event:
Action:
1.
2.

Expected security decision:
Expected response:
Expected data state:
Expected audit/security event:
Forbidden disclosure:
Forbidden side effects:
Resource limits:

Evidence:
Cleanup:
~~~

### Ma trận asset-threat-control-test

| Asset | Threat | Boundary | Control | Test ID | Evidence |
|---|---|---|---|---|---|
| Payment state | Spoofing/Tampering | Partner → Webhook API | Signature, replay check, idempotency | TC-SEC-WH-02 | Signature result, payment state |
| Customer documents | Information Disclosure | API → Object Store | Tenant/object authorization | TC-SEC-FILE-07 | Response, owner/tenant, audit |
| Tenant records | Elevation of Privilege | Client → API | Server-side authorization | TC-SEC-TENANT-01 | Principal, resource scope, response |
| Audit records | Repudiation/Tampering | Service → Audit Store | Append-only access and audit policy | TC-SEC-AUDIT-01 | Audit record and access decision |
| API capacity | Denial of Service | Public client → API | Rate, size and concurrency limits | TC-SEC-AVAIL-01 | Metrics, rejection and recovery |

Các ID là ví dụ minh họa. Trong dự án, liên kết với threat model, security requirement, risk register và test management thực tế.

## 20. Quy trình thiết kế tình huống bảo mật

1. **Xác định asset:** dữ liệu, chức năng, danh tính và tài nguyên cần bảo vệ.
2. **Xác định actor:** người dùng, service, đối tác và tác nhân có quyền hạn khác nhau.
3. **Vẽ data flow:** request, response, event, file và nơi lưu trữ.
4. **Đánh dấu trust boundary:** mọi nơi dữ liệu hoặc quyền đi qua vùng tin cậy khác.
5. **Liệt kê giả định:** xác thực, phân quyền, validation, signature, limit và audit.
6. **Phân loại threat:** dùng STRIDE hoặc nhóm phù hợp.
7. **Viết scenario:** asset, actor, entry point, hành động và điều kiện.
8. **Định nghĩa expected:** allow/deny, response, state, audit và forbidden side effect.
9. **Ưu tiên:** dựa trên impact, likelihood, exposure và khả năng phục hồi.
10. **Chuẩn bị môi trường:** dữ liệu giả lập, credential thử nghiệm và giới hạn phạm vi.
11. **Thu thập bằng chứng:** request, response, state, log, trace và audit.
12. **Truy vết:** liên kết Threat ID, Control ID, Requirement ID, Risk ID và Test ID.

## 21. Checklist trước khi hoàn tất

- [ ] Asset và mức độ nhạy cảm được xác định.
- [ ] Actor và năng lực của từng actor được mô tả.
- [ ] Luồng dữ liệu và trust boundary được vẽ hoặc ghi rõ.
- [ ] Giả định tin cậy tại mỗi boundary được xác định.
- [ ] Threat được phân loại theo STRIDE hoặc phương pháp tương đương.
- [ ] Mỗi threat có security control và expected result cụ thể.
- [ ] Có test cho hành vi được phép và bị từ chối.
- [ ] Có test cho dữ liệu từ client, webhook, file, queue và service khi phù hợp.
- [ ] Authentication và authorization được kiểm tra ở server boundary.
- [ ] Có kiểm tra tenant/object/field scope khi liên quan.
- [ ] Không có dữ liệu nhạy cảm hoặc side effect trái phép khi deny.
- [ ] Audit có actor, action, resource, time và outcome cần thiết.
- [ ] Rate, size, concurrency và deadline được kiểm tra theo policy.
- [ ] Fixture và credential là dữ liệu thử nghiệm an toàn.
- [ ] Môi trường và phạm vi chạy được kiểm soát.
- [ ] Bằng chứng đủ để xác nhận kiểm soát đã hoạt động.
- [ ] Threat, control, requirement, risk và test được liên kết.

## Kết luận

Tình huống bảo mật có giá trị khi bắt đầu từ tài sản, tác nhân, luồng dữ liệu và ranh giới tin cậy. STRIDE giúp tìm các nhóm mối đe dọa; security requirement và expected result biến chúng thành test có thể chạy, quan sát và truy vết. Khi kiểm tra cả request hợp lệ lẫn hành vi bị từ chối, đồng thời xác minh dữ liệu, side effect, audit và giới hạn tài nguyên tại từng boundary, bộ test phản ánh được các rủi ro thực tế thay vì chỉ kiểm tra luồng chức năng thông thường.
