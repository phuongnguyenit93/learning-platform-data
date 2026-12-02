# Đồng bộ offline và dữ liệu tạm trên ứng dụng di động: Thiết kế bảo vệ quyền riêng tư

## 1. Bài toán: ứng dụng vẫn hoạt động khi không có mạng

Một ứng dụng giao hàng cần hiển thị danh sách điểm đến khi nhân viên đi qua vùng mất sóng. Ứng dụng ghi nhận trạng thái giao thành công ngay trên thiết bị, rồi đồng bộ khi có kết nối. Đây là một yêu cầu hợp lý về khả năng sử dụng. Tuy nhiên, nếu toàn bộ dữ liệu khách hàng, địa chỉ, điện thoại, ảnh giao hàng và lịch sử đơn được tải về và giữ vô thời hạn, ứng dụng đã tạo ra một kho dữ liệu cá nhân ngoài máy chủ trung tâm.

**Đồng bộ offline** là cơ chế cho phép người dùng đọc hoặc thay đổi một tập dữ liệu cục bộ khi tạm thời không có kết nối, sau đó trao đổi những thay đổi hợp lệ với máy chủ. **Dữ liệu tạm** là thông tin được tạo, tải, sao chép hoặc xử lý trong thời gian ngắn để phục vụ một thao tác, như ảnh chụp chưa gửi, file giải nén, bản nháp biểu mẫu, kết quả API lưu cache và hàng đợi tải lên.

Hai loại dữ liệu này thường giao nhau: một ảnh chụp chỉ định giữ tạm vài phút có thể nằm trong outbox nhiều ngày nếu tải lên thất bại. Vì vậy, việc gắn nhãn “tạm” không đủ; phải thiết kế **lý do lưu, nơi lưu, thời hạn, quyền đọc, cách đồng bộ và cách xóa**.

Trong module `SECURITY_DATA_PROTECTION_PRIVACY`, bài học đặt offline sync và temporary storage trong toàn bộ vòng đời bảo vệ dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu, quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân loại dữ liệu nào được phép lưu offline và dữ liệu nào chỉ cần tồn tại trong bộ nhớ hoặc file tạm.
2. Thiết kế cơ chế local store, outbox, đồng bộ tăng dần và xử lý xung đột an toàn.
3. Đánh giá rủi ro khi mất thiết bị, đổi tài khoản, hết quyền, khôi phục backup hoặc thiết bị lâu ngày không có mạng.
4. Thiết lập thời hạn lưu, mã hóa phù hợp, phân quyền và quy trình dọn dẹp dữ liệu tạm.
5. Ngăn dữ liệu đã xóa hoặc đã thu hồi quyền bị phục hồi từ cache và các thay đổi đồng bộ chậm.
6. Xây dựng ma trận kiểm thử chức năng, quyền riêng tư và an ninh cho trải nghiệm offline.

## 2. Mô hình kiến trúc offline-first

**Offline-first** là cách thiết kế cho phép thao tác quan trọng có trải nghiệm cục bộ trong khi mạng không ổn định. Nó không có nghĩa máy chủ từ bỏ quyền quyết định về danh tính, quyền truy cập, tính hợp lệ giao dịch hoặc chính sách lưu dữ liệu.

Một mô hình điển hình có:

- **UI và ứng dụng nghiệp vụ:** trình bày trạng thái hiện tại và ghi hành động của người dùng.
- **Local store:** cơ sở dữ liệu hoặc file thuộc vùng lưu trữ ứng dụng, chỉ chứa dữ liệu cần thiết cho tác vụ offline đã phê duyệt.
- **Outbox:** hàng đợi thay đổi do người dùng tạo nhưng chưa được máy chủ xác nhận.
- **Sync engine:** tiến trình phát hiện kết nối, kiểm tra phiên và chính sách, gửi thay đổi, nhận cập nhật và xử lý xung đột.
- **API/Sync service:** điểm tiếp nhận có xác thực, phân quyền theo đối tượng và trường, kiểm tra phiên bản, idempotency và trạng thái xóa.
- **Server-side source of truth:** nguồn quyết định cuối cùng cho các trạng thái nghiệp vụ quan trọng, quyền truy cập, thu hồi quyền và xóa dữ liệu.
- **Quản trị vòng đời:** thời hạn lưu, audit, xóa dữ liệu, yêu cầu của chủ thể và xử lý thiết bị không còn hoạt động.

```mermaid
flowchart TD
    U[Người dùng trên thiết bị] --> UI[Ứng dụng di động]
    UI <--> LS[(Local store được bảo vệ)]
    UI --> O[(Outbox thay đổi chưa đồng bộ)]
    UI --> N
    N{Mạng và phiên hợp lệ?} -->|Không| W[Giữ trạng thái chờ, áp dụng TTL]
    N -->|Có| E[Sync engine]
    O --> E
    E <--> API[Sync API: xác thực, phân quyền, kiểm phiên bản]
    API <--> S[(Dữ liệu máy chủ)]
    API --> P[Quy tắc thu hồi quyền, xóa, lưu giữ]
    E --> LS
    P --> E
    LS --> C[Cleanup: hết hạn, đổi tài khoản, logout]
```

Sơ đồ mang tính logic. Trong triển khai thực tế, việc xác thực và kiểm tra quyền phải diễn ra trên **mọi API**; không được coi cờ “đã đăng nhập lần trước” trong local store là bằng chứng người dùng vẫn có quyền với máy chủ.

### Ba trạng thái cần phân biệt

| Trạng thái | Điều ứng dụng biết | Hành vi phù hợp |
| --- | --- | --- |
| Online, phiên hợp lệ | Có thể xác minh quyền và nhận trạng thái mới từ server | Đồng bộ theo phạm vi được cấp, giới hạn dữ liệu |
| Offline, quyền cục bộ còn trong cửa sổ cho phép | Chỉ biết quyền đã kiểm chứng gần nhất và dữ liệu cache có thể cũ | Cho phép tác vụ offline đã được thiết kế, gắn rõ trạng thái chờ |
| Offline quá thời hạn hoặc đã biết quyền bị thu hồi | Không thể xác minh quyền hiện tại hoặc đã có tín hiệu từ chối | Khóa chức năng/ẩn hoặc xóa dữ liệu theo chính sách; yêu cầu kết nối xác minh lại |

Cửa sổ offline hợp lệ phải được thiết kế theo mức nhạy cảm và tác vụ. Đối với dữ liệu nhạy cảm, có thể hạn chế đọc offline hoàn toàn, hoặc yêu cầu xác thực lại khi kết nối trở lại. Thời gian cụ thể là quyết định dựa trên rủi ro, không có một mốc áp dụng cho mọi ứng dụng.

## 3. Phân loại dữ liệu trước khi cho phép lưu offline

Không phải thông tin nào hiển thị trong ứng dụng online cũng cần tồn tại khi mất mạng. Đội sản phẩm cần xác định **công việc nào phải hoàn thành offline** rồi phân loại từng trường dữ liệu.

| Loại dữ liệu | Ví dụ | Cách tiếp cận ban đầu |
| --- | --- | --- |
| Dữ liệu giao diện ít nhạy cảm | Ngôn ngữ, bố cục, danh mục mã lỗi | Có thể cache theo nhu cầu, đặt vòng đời phù hợp |
| Dữ liệu nghiệp vụ cần cho công việc offline | Mã công việc, điểm giao được giao hôm nay, trạng thái xử lý | Chỉ tải phạm vi thực sự cần; giới hạn số bản ghi và thời hạn |
| Dữ liệu cá nhân trực tiếp | Tên, số điện thoại, địa chỉ, ảnh hồ sơ | Chỉ lưu nếu tác vụ offline bắt buộc, ưu tiên giảm chi tiết |
| Dữ liệu nhạy cảm cao | Hồ sơ sức khỏe, dữ liệu tài chính chi tiết, giấy tờ định danh | Đánh giá riêng; hạn chế hoặc không hỗ trợ offline nếu không bảo đảm kiểm soát |
| Bí mật xác thực | Mật khẩu, refresh token, private key | Không đưa vào cơ sở dữ liệu/cache thông thường; quản lý bằng kho bảo vệ thích hợp |
| File tạm, ảnh, bản nháp | Ảnh chưa tải lên, attachment, form draft | Lưu tối thiểu, hạn chế tuổi thọ, có quy trình dọn dẹp |
| Telemetry, crash report | Stack trace, request ID, tên màn hình | Không chứa PII/secret ngoài nhu cầu đã đánh giá; TTL và quyền truy cập riêng |

**Giảm thu thập đi trước lưu trữ an toàn:** nếu chức năng chỉ cần mã công việc và trạng thái, không tải hồ sơ khách hàng đầy đủ “để dự phòng”. Một bản sao được mã hóa nhưng không cần thiết vẫn tạo thêm rủi ro lưu giữ, truy cập và xóa dữ liệu.

### Ví dụ: dữ liệu cho nhân viên giao hàng

Thiết kế chưa phù hợp: ứng dụng tải mọi đơn của cả khu vực trong 30 ngày, đầy đủ tên, điện thoại, ghi chú, địa chỉ, ảnh giấy tờ và lịch sử khiếu nại.

Thiết kế có giới hạn: tải **những đơn được giao cho ca làm việc hiện tại**, với mã đơn, vị trí điểm giao và thông tin liên hệ cần thiết; chỉ lấy dữ liệu bổ sung khi công việc thực tế yêu cầu, phân quyền theo nhân viên và khu vực, tự hết hạn theo chính sách. Thông tin không cần cho giao hàng không xuất hiện trong local store.

## 4. Vòng đời dữ liệu offline và dữ liệu tạm

Một dữ liệu cá nhân có thể đi qua nhiều lớp hơn người phát triển nhìn thấy ở màn hình chính:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant A as Ứng dụng
    participant L as Local store / file tạm
    participant Q as Outbox
    participant S as Sync API
    U->>A: Nhập trạng thái hoặc chụp ảnh
    A->>L: Lưu dữ liệu tối thiểu có thời hạn
    A->>Q: Tạo thao tác đồng bộ và mã idempotency
    Note over Q: Chưa được xác nhận, có thể offline
    Q->>S: Gửi khi có mạng và phiên hợp lệ
    S->>S: Xác thực, phân quyền, kiểm phiên bản
    S-->>Q: Kết quả/phiên bản, hoặc lỗi xung đột
    Q->>L: Áp dụng kết quả đã xác nhận
    L->>L: Xóa file tạm/bản sao không còn cần
    S-->>A: Lệnh thu hồi hoặc thay đổi phạm vi dữ liệu
    A->>L: Xóa/khóa dữ liệu ngoài phạm vi
```

Từ sơ đồ có thể rút ra ba yêu cầu:

1. **Thành công trong UI không đồng nghĩa đã được máy chủ xác nhận.** Khi offline, giao diện cần phân biệt “đã lưu trên thiết bị” với “đã đồng bộ”.
2. **Dữ liệu ở outbox cũng cần thời hạn và bảo vệ.** Một ảnh lỗi tải lên có thể bị giữ lâu nếu không có cơ chế hết hạn.
3. **Dọn dẹp phải diễn ra ở nhiều thời điểm:** sau khi upload thành công, khi hủy tác vụ, khi hết hạn, khi logout/đổi tài khoản và khi nhận sự kiện thu hồi từ máy chủ.

## 5. Lưu cục bộ: vùng lưu và mã hóa phù hợp

Các lựa chọn lưu trên di động có đặc tính khác nhau. Không được xem “nằm trong thư mục của ứng dụng” là bảo vệ hoàn chỉnh.

| Vùng lưu | Dùng cho | Rủi ro cần xem xét |
| --- | --- | --- |
| Bộ nhớ tiến trình | Dữ liệu ngắn hạn trong lúc xử lý | Có thể tồn tại cho đến khi bộ nhớ bị ghi đè; crash dump/snapshot có thể tạo bản sao |
| Database cục bộ | Dữ liệu offline có cấu trúc, trạng thái và outbox | Một số hệ quản trị cục bộ không mã hóa mặc định; cần kiểm soát backup và quyền |
| File riêng của ứng dụng | Ảnh chụp, biểu mẫu, tài liệu tạm | Có thể được sao lưu, chia sẻ, copy hoặc bị bỏ quên sau lỗi |
| Keychain/Keystore-backed storage | Khóa và thông tin xác thực theo khả năng nền tảng | Cần cấu hình chính xác quyền truy cập, khóa thiết bị, chính sách backup/khôi phục |
| Cache hệ thống/SDK | Ảnh thu nhỏ, mạng, WebView, thư viện bên thứ ba | Thời hạn và cơ chế xóa có thể khác local database |
| Shared storage/Downloads | File người dùng chủ động xuất | Dễ bị ứng dụng khác hoặc người dùng chuyển tiếp; không thích hợp làm kho tạm mặc định |

### Nguyên tắc nền tảng

- Dùng **app sandbox** và quyền file tối thiểu. Chỉ cấp quyền lưu trữ/chia sẻ ra ngoài khi thực sự cần.
- Mã hóa dữ liệu nhạy cảm khi lưu theo cơ chế đã được đánh giá. **SQLite thông thường không tự động mã hóa toàn bộ database**; cần giải pháp mã hóa phù hợp nếu muốn bảo vệ nội dung database.
- Giữ khóa mã hóa trong cơ chế khóa được hệ điều hành hỗ trợ, hạn chế đưa khóa trực tiếp vào code, config hoặc log.
- Tách phạm vi dữ liệu theo tài khoản/tenant. Một thiết bị đăng nhập nhiều tài khoản không được dùng chung bảng cache thiếu ràng buộc danh tính.
- Loại dữ liệu nhạy cảm không cần phục hồi khỏi backup; cấu hình backup theo loại dữ liệu và yêu cầu khôi phục đã phân tích.
- Không suy luận rằng dữ liệu không thể truy cập trên thiết bị bị root/jailbreak hoặc đã bị xâm nhập. Mã hóa, khóa màn hình và chính sách hệ điều hành làm giảm rủi ro chứ không tuyệt đối.

### Android và iOS: những điểm cần kiểm tra

**Android:** dùng Android Keystore cho khóa theo khả năng nền tảng; tách file trong vùng riêng ứng dụng, kiểm soát quy tắc Auto Backup/data extraction, không đưa dữ liệu cần hạn chế vào storage dùng chung. Khi dùng database mã hóa, phải chọn, tích hợp và kiểm thử thư viện phù hợp; không suy luận rằng mọi ứng dụng dùng Room đều có database mã hóa.

**iOS/iPadOS:** dùng Keychain cho bí mật phù hợp và cơ chế Data Protection/file protection cho file nhạy cảm; xem xét thuộc tính truy cập khi thiết bị bị khóa, bảo vệ bản sao lưu và đánh dấu dữ liệu cache không cần thiết tránh backup. Không coi mọi file thuộc app container đều mặc nhiên có cùng mức bảo vệ hoặc cùng chính sách sao lưu.

Lựa chọn cụ thể phụ thuộc mục đích sử dụng, yêu cầu truy cập ở nền, các phiên bản nền tảng được hỗ trợ và mức nhạy cảm. Các API bảo mật có tên hoặc hành vi khác nhau giữa phiên bản OS nên cần kiểm tra tài liệu nền tảng khi triển khai thực tế.

## 6. Dữ liệu tạm: “tạm” phải có thời hạn, phạm vi và điểm xóa

Ứng dụng có thể sinh dữ liệu tạm mà nhóm nghiệp vụ không trực tiếp quản lý. Các bản sao này thường bị bỏ sót trong kiểm kê:

| Nơi dữ liệu tạm sinh ra | Ví dụ | Kiểm soát cần thiết |
| --- | --- | --- |
| Bản nháp form | Địa chỉ sửa dở, ghi chú, thông tin liên hệ | Chỉ lưu trường cần cho khôi phục; TTL, xóa khi gửi/hủy hoặc logout |
| Tập tin upload | Ảnh, chữ ký, bản scan | Lưu trong vùng riêng được bảo vệ; xóa sau khi xác nhận xử lý hoặc hết hạn |
| File trung gian | File nén/giải nén, ảnh đã chuyển định dạng | Dọn theo `finally` hoặc job cleanup; kiểm soát khi app bị dừng đột ngột |
| Cache ảnh/thumbnail | Ảnh đại diện, bằng chứng giao hàng | Xác định loại được phép cache; giới hạn dung lượng, tuổi thọ và backup |
| HTTP cache/WebView | Nội dung API, HTML đã đăng nhập | Chính sách cache phù hợp; xóa dữ liệu phiên và nội dung cá nhân khi cần |
| Clipboard, share sheet | Địa chỉ, mã hoặc đường dẫn người dùng sao chép | Hạn chế tự động ghi clipboard; minh bạch khi xuất/chia sẻ; không coi là nơi lưu riêng của app |
| Notification, app switcher preview | Dòng thông báo, ảnh màn hình gần nhất | Giảm chi tiết trên màn hình khóa; che màn hình nhạy cảm khi ứng dụng vào nền nếu phù hợp |
| Crash/analytics/debug | Payload bị ghi vô tình trong lỗi | Loại dữ liệu nhạy cảm trước khi ghi; kiểm soát SDK, retention và chia sẻ |
| Outbox và retry queue | Yêu cầu chưa gửi hoặc đã gửi nhưng chưa ack | Mã hóa, kiểm phiên/quyền, hạn dùng và xóa khi ack |

**Không nên đặt dữ liệu nhạy cảm trong file tạm mặc định của hệ điều hành nếu chưa hiểu chính sách backup, chia sẻ và dọn dẹp.** Một thao tác thành công phải có bước cleanup; một thao tác thất bại hoặc app crash cũng phải có cơ chế cleanup ở lần mở sau hoặc job nền khi điều kiện cho phép.

### Mẫu xử lý file tạm có dọn dẹp

```text
upload_attachment(authorized_task, source_file):
    assert task_is_allowed_for_current_account(authorized_task)
    temp_path = create_private_protected_temp_file()
    try:
        convert_to_approved_format(source_file, temp_path)
        strip_unnecessary_metadata(temp_path)
        validate_size_and_content_type(temp_path)
        response = upload_with_authenticated_scoped_request(temp_path)
        require_server_confirmation(response)
        return response.attachment_ref
    finally:
        best_effort_remove_temp_file(temp_path)
        schedule_cleanup_of_orphaned_files()
```

Đây là mã giả, không phải thư viện sẵn sàng sử dụng. Bước xóa file là **best effort**: phần mềm có thể bị dừng trước khi chạy `finally`; xóa tên file không bảo đảm mọi bản sao vật lý đã biến mất trên bộ nhớ flash hoặc backup. Biện pháp giảm rủi ro tốt hơn là mã hóa đúng cách, tránh bản sao không cần thiết, cô lập vùng lưu và có job thu hồi/dọn dẹp định kỳ.

## 7. Thiết kế offline scope và thời hạn lưu

Trước khi tải dữ liệu xuống, nên xác định:

1. **Ai:** người đang đăng nhập, tài khoản hoặc nhân viên được giao việc; ứng dụng đa tenant phải tách ranh giới.
2. **Cái gì:** danh sách bản ghi và trường cần để hoàn thành công việc offline.
3. **Khi nào:** dữ liệu phục vụ ca làm việc/ngày công việc nào; thời điểm hết hiệu lực.
4. **Trong bao lâu:** tối đa bao lâu thiết bị được phép tiếp tục hiển thị dữ liệu mà không xác minh lại?
5. **Để làm gì:** xem, ghi bản nháp, chấp nhận công việc hay hoàn thành tác vụ.
6. **Khi thay đổi:** điều gì xảy ra nếu phân công bị hủy, tài khoản bị khóa, người dùng logout hoặc yêu cầu xóa được xử lý ở server?

Ví dụ mô tả chính sách (giá trị thời gian chỉ là minh họa, không phải chuẩn chung):

```yaml
offline_policy:
  purpose: delivery_shift
  authorized_scope: assigned_deliveries
  allowed_fields:
    - delivery_ref
    - route_stop
    - delivery_status
    - recipient_contact_when_needed
  max_offline_age_hours: 12
  max_local_retention_hours: 24
  clear_on_logout: true
  clear_on_account_switch: true
  exclude_sensitive_cache_from_backup: true
  require_reauthorization_on_reconnect: true
```

Cấu hình thực tế phải do hệ thống quản trị chính sách kiểm soát, được server thực thi ở các API liên quan. Giá trị `max_offline_age_hours` trong local file không thể tự chứng minh rằng quyền còn hợp lệ nếu thiết bị bị can thiệp. Tác vụ nhạy cảm nên cân nhắc **không cho phép offline** hoặc cấp một phạm vi offline rất ngắn.

## 8. Outbox: hàng đợi thay đổi offline

Outbox ghi các thao tác chưa được server xác nhận. Nó giúp app không mất dữ liệu nhập khi mất mạng, nhưng cũng kéo dài thời gian tồn tại của dữ liệu cá nhân.

Một trạng thái thao tác có thể gồm:

| Trạng thái | Ý nghĩa | Quy tắc |
| --- | --- | --- |
| `local_pending` | Thao tác đã lưu cục bộ, chưa gửi | Hiển thị “chờ đồng bộ”; bảo vệ dữ liệu ở local |
| `sending` | Đang gửi; chưa có xác nhận cuối | Có thể retry an toàn bằng cùng idempotency key |
| `acknowledged` | Server xác nhận đã áp dụng | Dọn payload tạm, chỉ giữ metadata tối thiểu cần thiết |
| `conflict` | Server không chấp nhận vì phiên bản/quy tắc | Không âm thầm ghi đè; yêu cầu xử lý theo chính sách |
| `rejected` | Không được phép hoặc dữ liệu không hợp lệ | Không retry vô hạn; thông báo và xóa/giữ bản nháp có thời hạn theo nhu cầu |
| `expired` | Quá hạn để gửi hoặc không còn mục đích | Không tự gửi khi trở lại online; xóa theo chính sách |

Dữ liệu outbox nên gồm **bản thay đổi tối thiểu**, không sao chép nguyên toàn bộ object. Ví dụ chỉ gửi trạng thái giao hàng mới, mã công việc và phiên bản mà người dùng đang chỉnh; không đóng gói hồ sơ đầy đủ của khách trong mỗi item.

### Ví dụ item outbox

```json
{
  "operation_id": "op_6F2J",
  "account_scope": "tenant_42:user_187",
  "entity_type": "delivery",
  "entity_ref": "del_903",
  "action": "set_status",
  "base_version": 8,
  "changes": {
    "status": "delivered"
  },
  "created_at": "2026-11-30T03:00:00Z",
  "expires_at": "2026-11-30T15:00:00Z"
}
```

Dữ liệu là ví dụ. `operation_id` phải đủ khó va chạm để retry; `account_scope` cần được ràng buộc với danh tính hiện tại và quyền server. Outbox có thể chứa cả dữ liệu cá nhân dù chỉ là mã công việc và trạng thái; cần mã hóa, phân quyền nội bộ và TTL. Nếu có thay đổi ảnh hay địa chỉ, đánh giá riêng cách lưu file tạm và metadata.

## 9. Giao thức đồng bộ: gửi, nhận, xác nhận và retry

Một sync engine có thể dùng các bước sau:

1. Xác định trạng thái mạng và điều kiện chạy nền, kiểm tra đồng ý/mục đích nếu cần.
2. Kiểm tra tài khoản hiện tại, phiên đăng nhập và cửa sổ truy cập offline.
3. Gửi các thao tác outbox hợp lệ với `operation_id` không đổi qua lần retry.
4. Server xác thực, phân quyền theo đối tượng/trường, kiểm phiên bản và idempotency; chỉ trả kết quả cần thiết.
5. Ứng dụng chỉ đánh dấu `acknowledged` sau khi đã nhận và lưu bền vững xác nhận của server.
6. Tải các thay đổi được phép từ server theo cursor, gồm cả trạng thái xóa/thu hồi.
7. Áp dụng cập nhật trong giao dịch cục bộ, sau đó mới lưu checkpoint/cursor.
8. Dọn dữ liệu cũ và file tạm đã hết mục đích.

```mermaid
sequenceDiagram
    participant D as Thiết bị
    participant Q as Local outbox
    participant API as Sync API
    participant DB as Server DB

    D->>Q: Tạo op_6F2J, base_version=8
    Note over D,Q: Offline: hiện chờ đồng bộ
    D->>API: POST thao tác, op_6F2J
    API->>API: Xác thực, kiểm quyền, hạn dùng
    API->>DB: Kiểm phiên bản, áp dụng một lần
    DB-->>API: version=9
    API-->>D: acknowledged, version=9
    D->>Q: Đánh dấu ack và xóa payload không cần
    D->>API: GET thay đổi với cursor hợp lệ
    API-->>D: Các bản ghi và tombstone trong phạm vi
    D->>D: Transaction cập nhật local và cursor
```

### Khi mạng ngắt sau khi server đã nhận

Thiết bị có thể không nhận được phản hồi, nên retry cùng thao tác. Nếu server đã xử lý thành công, một `operation_id`/idempotency key được quản lý đúng cách giúp trả lại kết quả mà không áp dụng lần hai.

Idempotency không tự phát sinh chỉ vì client gửi một chuỗi ngẫu nhiên. Server phải **lưu trạng thái xử lý trong phạm vi thích hợp và ràng buộc kết quả với cùng người gọi, tài nguyên và payload**. Nếu dùng khóa trùng cho payload khác, server phải từ chối. Thời hạn giữ khóa idempotency và TTL outbox phải được thiết kế tương thích.

### Backoff và nguồn lực thiết bị

Retry cần có exponential backoff, jitter và số lần thử/độ tuổi tối đa. Tôn trọng giới hạn tác vụ nền, pin, dữ liệu di động và trạng thái mạng theo hệ điều hành. Không loop liên tục khi mất sóng. Cơ chế chạy nền của Android/iOS không bảo đảm đồng bộ đúng một thời điểm cố định; UX cần phản ánh trạng thái chưa đồng bộ.

## 10. Thiết kế Sync API theo nguyên tắc dữ liệu tối thiểu

Một API mẫu xử lý batch thay đổi (minh họa hợp đồng, không phải chuẩn bắt buộc):

```http
POST /v1/sync/mutations
Authorization: Bearer <short-lived-access-token>
Content-Type: application/json

{
  "operations": [
    {
      "operation_id": "op_6F2J",
      "entity_ref": "del_903",
      "action": "set_status",
      "base_version": 8,
      "changes": { "status": "delivered" }
    }
  ]
}
```

Response:

```json
{
  "results": [
    {
      "operation_id": "op_6F2J",
      "result": "acknowledged",
      "entity_ref": "del_903",
      "server_version": 9
    }
  ]
}
```

Với luồng nhận dữ liệu:

```http
GET /v1/sync/changes?cursor=opaque_cursor_72Q&limit=100
Authorization: Bearer <short-lived-access-token>
```

Response mẫu:

```json
{
  "changes": [
    {
      "entity_ref": "del_903",
      "version": 9,
      "data": {
        "status": "delivered"
      }
    },
    {
      "entity_ref": "del_811",
      "version": 12,
      "deleted": true
    }
  ],
  "next_cursor": "opaque_cursor_72R",
  "has_more": false
}
```

**API phải tự quyết định các bản ghi được phép trả dựa trên danh tính và quyền server**, không tin `account_scope` hoặc `tenant_id` tự khai ở query/body. Cursor phải ràng buộc phù hợp với người nhận/phạm vi và được bảo vệ khỏi can thiệp; cursor không thay thế xác thực. Cần giới hạn số thay đổi, dung lượng response, số operation, trường cho phép và thời gian xử lý.

Một cursor quá cũ có thể không còn khả dụng do lịch sử thay đổi đã bị dọn. Server cần trả tín hiệu yêu cầu **tái đồng bộ có kiểm soát**, thay vì âm thầm lấy toàn bộ dữ liệu không giới hạn. Khi snapshot mới được gửi, phải xét lại toàn bộ quyền hiện tại; client không được giữ dữ liệu ngoài phạm vi cũ chỉ vì cursor bị lỗi.

## 11. Đồng bộ phiên bản và xử lý xung đột

Offline cho phép nhiều thiết bị thay đổi một bản ghi mà không thấy hoạt động của nhau. Khi kết nối lại, không thể luôn “lấy bản cuối theo thời gian máy khách” vì đồng hồ thiết bị có thể sai hoặc bị can thiệp.

Ví dụ:

- Thiết bị A xem đơn phiên bản 8 và đổi trạng thái thành `delivered`.
- Thiết bị B xem phiên bản 8 và đổi thành `cancelled`.
- B gửi trước, server chuyển sang phiên bản 9.
- A gửi sau kèm `base_version=8`.

Nếu server ghi đè không kiểm soát, quyết định của B có thể bị mất. Kết quả thích hợp tùy quy tắc nghiệp vụ; thường server báo xung đột thay vì tự động ghi đè.

| Chiến lược | Khi phù hợp | Rủi ro |
| --- | --- | --- |
| Server wins | Dữ liệu server có tính thẩm quyền, ví dụ quyền, phân công, hủy đơn | Mất thay đổi cục bộ nếu không được thông báo |
| Client wins | Trường hợp rất cụ thể được nghiệp vụ cho phép | Có thể ghi đè thay đổi mới hoặc dữ liệu đã bị thu hồi |
| Last-write-wins | Dữ liệu ít nhạy cảm, xung đột không quan trọng và đồng hồ/ordering kiểm soát | Sai do thời gian lệch, mất cập nhật, có thể hồi sinh dữ liệu đã xóa |
| Compare-and-swap/version check | Trạng thái quan trọng, một bản ghi nhiều thiết bị cùng sửa | Cần xử lý conflict trong UI/API |
| Merge theo trường | Hai thay đổi độc lập, có quy tắc rõ | Có thể tạo trạng thái tổng hợp không hợp lệ |
| CRDT/operation-based merge | Dữ liệu cộng tác có toán tử giao hoán được thiết kế cẩn thận | Phức tạp, không phù hợp mọi ràng buộc nghiệp vụ |
| Người dùng xác nhận xung đột | Nội dung nháp hoặc thông tin cần quyết định của người dùng | Cần UX dễ hiểu và hạn chế lộ dữ liệu trong màn hình so sánh |

### Server kiểm tra phiên bản và quyền

```text
apply_mutation(identity, mutation):
    assert valid_session(identity)
    assert policy.allows(identity, mutation.entity_ref, mutation.action)
    assert mutation.not_expired()
    assert allowlisted_fields(mutation.changes)
    prior = idempotency.lookup_scoped(identity, mutation.operation_id)
    if prior exists:
        assert prior.payload_matches(mutation)
        return prior.result
    begin_transaction()
      entity = load_and_lock_authorized_entity(identity, mutation.entity_ref)
      assert entity.not_deleted_and_not_revoked()
      if entity.version != mutation.base_version:
          result = conflict_with_minimal_fields(entity.version)
      else:
          result = apply_business_validated_changes(entity, mutation)
      persist_idempotency_result(identity, mutation.operation_id, result)
    commit_transaction()
    return result
```

Đây là mã giả minh họa. Bảo đảm atomicity giữa cập nhật nghiệp vụ và bản ghi idempotency phụ thuộc mô hình lưu trữ; khi triển khai phân tán phải có thiết kế giao dịch, ràng buộc duy nhất hoặc cơ chế tương đương. Không nên lưu giá trị payload nhạy cảm trong audit/idempotency lâu hơn cần thiết. Nếu server trả conflict, response chỉ nên chứa thông tin tối thiểu cần để xử lý và không tự động tiết lộ bản ghi của người khác.

### Trường hợp đặc biệt: dữ liệu đã xóa

**Xóa phải thắng việc đồng bộ thay đổi cũ khi chính sách yêu cầu.** Nếu người dùng đã xóa bản nháp hoặc server đã hủy phân công, thao tác offline cũ không được âm thầm tạo lại bản ghi. Cần version, tombstone hoặc quy tắc từ chối thích hợp ở phía server.

## 12. Tombstone, thu hồi quyền và ngăn dữ liệu “sống lại”

**Tombstone** là dấu hiệu một bản ghi đã bị xóa hoặc không còn khả dụng, giúp client biết phải gỡ bỏ bản sao cục bộ. Ví dụ:

```json
{
  "entity_ref": "del_811",
  "version": 12,
  "deleted": true,
  "effective_at": "2026-11-30T03:30:00Z"
}
```

Một hệ thống đồng bộ chỉ gửi các bản ghi “đang tồn tại” có thể khiến thiết bị offline lâu ngày giữ mãi dữ liệu cũ. Tombstone hoặc cơ chế full resync/lease theo phạm vi là cách truyền trạng thái xóa để client không hồi sinh dữ liệu.

### Những điểm bắt buộc thiết kế

1. **Định danh và phiên bản xóa:** nhận diện thao tác xóa mới hơn các thay đổi cũ.
2. **Thời hạn giữ tombstone:** đủ theo cửa sổ đồng bộ hợp lệ hoặc có quy trình tái đồng bộ bắt buộc khi thiết bị quá cũ.
3. **Thu hồi phân công/quyền đọc:** server phải ngừng trả dữ liệu ngay khi quyền hết, đồng thời gửi tín hiệu dọn cache khi thiết bị kết nối.
4. **Client không online:** không thể bảo đảm đã xóa ngay lập tức trên một thiết bị đang tắt/mất mạng. Vì vậy cần TTL offline, mã hóa, giới hạn dữ liệu tải về và cơ chế khóa.
5. **Outbox cũ:** khi reconnect, server phải từ chối thao tác vào bản ghi đã bị xóa hoặc ngoài quyền; không tự áp dụng vì client nói thao tác đã tạo từ trước.
6. **Backup/restore:** khi ứng dụng khôi phục từ snapshot cũ, phải đối chiếu quyền và trạng thái xóa trước khi sử dụng/đồng bộ.

Tombstone là dữ liệu kỹ thuật cần lưu có thời hạn và phạm vi. Nếu chứa mã cá nhân hoặc có khả năng liên kết, bản thân nó cũng thuộc kiểm soát dữ liệu cá nhân.

### Ví dụ yêu cầu xóa dữ liệu cá nhân

Khách hàng gửi yêu cầu xóa hợp lệ và server đã xử lý trong phạm vi áp dụng. Một thiết bị nhân viên có thể vẫn đang offline với thông tin khách hàng cũ. Hệ thống cần:

- Dừng truy cập từ server ngay theo quyết định xóa/thu hồi.
- Chặn mọi thao tác đồng bộ cũ nhằm phục hồi dữ liệu đã xóa.
- Truyền tombstone hoặc chính sách tái đồng bộ khi thiết bị kết nối trở lại.
- Áp dụng giới hạn đọc offline đã thiết kế để giảm thời gian dữ liệu còn hiện trên thiết bị.
- Ghi nhận phạm vi đã xử lý và những giới hạn kỹ thuật thực tế; không hứa đã xóa mọi bản sao khi không kiểm soát được thiết bị chưa kết nối hoặc bản sao lưu.

Các ngoại lệ hoặc nghĩa vụ lưu giữ hợp lệ cần được quản lý theo quy trình riêng, không suy diễn rằng cứ có yêu cầu xóa là được loại toàn bộ bằng chứng cần lưu hợp pháp.

## 13. Đăng nhập, hết phiên, logout và dùng chung thiết bị

Một rủi ro thường bị bỏ sót là **người khác cầm cùng điện thoại hoặc thiết bị đổi tài khoản**. Thiết kế phải xem dữ liệu cục bộ thuộc phạm vi danh tính, tenant và thiết bị cụ thể.

### Khi logout hoặc đổi tài khoản

- Dừng tiến trình đồng bộ và không gửi outbox bằng thông tin xác thực của tài khoản mới.
- Thu hồi hoặc loại bỏ token phiên trong kho bí mật theo chính sách.
- Xóa local store, cache, bản nháp, file tạm và chỉ mục có dữ liệu thuộc tài khoản cũ trong phạm vi kiểm soát.
- Xóa trạng thái hiển thị, notification nhạy cảm và dữ liệu trong các SDK có cơ chế reset được hỗ trợ.
- Khóa hoặc xóa các khóa mã hóa theo tài khoản nếu chính sách sử dụng crypto-erasure.
- Chỉ tải dữ liệu theo quyền mới sau khi xác thực và lấy scope mới từ server.

### Khi quyền thay đổi trong lúc offline

Client không thể biết ngay việc tài khoản bị vô hiệu hóa ở server khi hoàn toàn không có mạng. Biện pháp giảm rủi ro gồm giới hạn tuổi cache, chỉ cho phép các thao tác offline được duyệt, yêu cầu xác thực cục bộ phù hợp và **kiểm tra lại tại server khi reconnect**. Đối với dữ liệu rất nhạy cảm, lựa chọn phù hợp có thể là không cho phép offline.

### Khóa ứng dụng và xác thực sinh trắc học

Mã PIN hoặc sinh trắc học có thể bảo vệ thao tác mở ứng dụng, nhưng phải thiết kế đúng cách với cơ chế do hệ điều hành hỗ trợ. Sinh trắc học cục bộ không tự xác minh quyền truy cập server và không thay thế session management. Trên thiết bị dùng chung, cần cân nhắc session timeout, auto-lock khi app vào nền và che nội dung nhạy cảm khỏi preview.

### Remote logout và remote wipe

Lệnh xóa từ xa chỉ có thể được thực thi khi thiết bị nhận lệnh qua một kênh hoạt động thích hợp. **Không thể bảo đảm xóa ngay trên thiết bị đang offline, bị tắt hoặc không còn nằm trong quyền điều khiển của hệ thống**. Vì thế, giảm lượng dữ liệu lưu, áp dụng TTL và bảo vệ khóa cục bộ phải có từ trước sự cố.

## 14. Backup, khôi phục và vòng đời dữ liệu

Cơ chế backup của thiết bị, của người dùng và của tổ chức có thể giữ bản sao ngoài dự kiến. Ví dụ một app xóa local database khi logout nhưng bản backup cũ vẫn chứa database và file đính kèm.

Với từng loại dữ liệu, cần quyết định:

| Dữ liệu | Có cần backup không? | Cách tiếp cận |
| --- | --- | --- |
| Cache có thể tải lại từ server | Thường không | Loại khỏi backup; dọn khi hết hạn |
| Outbox chưa xác nhận | Có thể cần khôi phục, tùy mức quan trọng | Đánh giá rủi ro mất thao tác và bảo mật; lưu/khôi phục có điều kiện |
| Tệp tạm chuyển đổi | Không | Vùng lưu tạm phù hợp, loại backup, dọn sau xử lý |
| Cấu hình không nhạy cảm | Có thể | Backup theo chính sách |
| Khóa bí mật/thông tin xác thực | Không copy qua file backup thông thường | Dùng cơ chế an toàn do nền tảng hỗ trợ |
| Dữ liệu cá nhân offline nhạy cảm | Chỉ khi có nhu cầu và kiểm soát rõ | Giảm lượng, mã hóa, đánh giá khôi phục/thu hồi/xóa |

**Sau khi restore**, app không được tin rằng cache và quyền trong backup vẫn hợp lệ. Cần xác thực lại, kiểm tra tenant, lease/cursor, phiên bản bản ghi và trạng thái thu hồi trước khi tiếp tục sử dụng. Nếu không thể xác minh, nên khóa dữ liệu đã restore cho đến khi có điều kiện thích hợp hoặc xóa theo chính sách.

### Giữ dữ liệu và xóa theo thời hạn

Đặt lịch dọn theo sự kiện và theo tuổi dữ liệu:

- Hết ca làm, hoàn tất công việc hoặc người dùng hủy thao tác.
- Upload được máy chủ xác nhận.
- Hết hạn dữ liệu offline.
- Đổi tài khoản, logout, thu hồi quyền.
- Mở lại app sau crash hoặc phiên sync dang dở.
- Thay đổi cấu trúc schema và migration không còn cần dữ liệu cũ.

Dọn dẹp phải cân nhắc tác vụ chưa hoàn tất: xóa outbox quá sớm có thể làm mất dữ liệu hợp lệ; giữ vô hạn có thể vi phạm chính sách lưu. Giải pháp là thiết kế trạng thái chờ có tuổi thọ rõ, cảnh báo và quy trình xử lý lỗi có trách nhiệm.

## 15. Những đường dữ liệu ngoài local database

Không phải mọi bản sao đều do lớp sync quản lý trực tiếp. Kiểm kê dữ liệu tạm phải bao quát:

1. **Ảnh và tài liệu:** album ảnh, trình chọn file, trình sửa ảnh, thumbnails, thư mục chia sẻ, các thư viện nén/giải nén.
2. **Network stack:** HTTP cache, request replay, cookie, WebView storage và các thư viện tự giữ payload retry.
3. **Background tasks:** worker/service chạy trong nền, job queue bị trì hoãn, thông tin trong notification hoặc lịch sử công việc.
4. **Crash và observability:** stack trace có request/response, breadcrumbs chứa tên, form values hoặc định danh người dùng.
5. **Clipboard và sharing:** nội dung đã sao chép ra clipboard hoặc truyền cho ứng dụng khác; app không kiểm soát hoàn toàn bản sao bên nhận.
6. **Hệ điều hành và backup:** snapshot app switcher, backup thiết bị, bản sao đám mây và khôi phục dữ liệu.
7. **Các SDK bên thứ ba:** analytics, A/B testing, quảng cáo, hỗ trợ khách hàng, chống gian lận có thể thu thập hoặc cache riêng.

Khi không cần, **không chuyển dữ liệu cá nhân cho các thành phần này**. Nếu phải sử dụng SDK hoặc chia sẻ tệp, làm rõ mục đích, bên nhận, loại dữ liệu, quyền truy cập, thời gian lưu và quy trình xóa. Ẩn nội dung trong UI không đủ nếu ảnh preview hoặc crash report vẫn chứa dữ liệu gốc.

## 16. API sync và quyền riêng tư: không tin dữ liệu từ client

Thiết bị ngoại tuyến có thể phát sinh lệnh trông hợp lệ nhưng đã mất quyền ở thời điểm gửi. Server phải tự thực thi mọi kiểm soát:

| Điều kiểm tra | Vì sao cần |
| --- | --- |
| Danh tính và phiên | Không chấp nhận token đã hết hạn hoặc thuộc tài khoản khác |
| Tenant, chủ thể và vai trò | Ngăn truy cập chéo người dùng/khách hàng và đọc quá phạm vi |
| Quyền ở cấp bản ghi | Thao tác trên đúng công việc/đơn được phân công hiện tại |
| Quyền ở cấp trường | Client không được thêm trường nhạy cảm vào payload |
| Mục đích và thời hạn | Không nhận dữ liệu của quy trình đã kết thúc hoặc vượt TTL |
| Phiên bản và trạng thái xóa | Ngăn ghi đè thay đổi mới hoặc hồi sinh bản ghi |
| Idempotency | Ngăn áp dụng lại thao tác khi retry |
| Giới hạn dữ liệu | Ngăn tải hàng loạt, batch quá lớn hoặc gửi attachment bất thường |
| Kiểm soát response | Trả kết quả tối thiểu, không echo dữ liệu cá nhân không cần |

Các lựa chọn công nghệ như TLS, certificate validation, token ngắn hạn, mTLS giữa dịch vụ hoặc chứng thực trạng thái thiết bị có thể hỗ trợ bảo vệ, nhưng phải dựa trên threat model. **Không tự coi certificate pinning, root detection hoặc device attestation là bảo đảm tuyệt đối** chống lại thiết bị đã bị kiểm soát.

Một nguyên tắc quan trọng: **tính toàn vẹn và phân quyền ở server không được phụ thuộc duy nhất vào đồng hồ thiết bị hoặc nhãn “thao tác tạo khi còn quyền” do client tự khai**. Khi nghiệp vụ cần chấp nhận thao tác ngoại tuyến được ủy quyền trước, phải có cơ chế chứng thực/phạm vi/giới hạn hợp lệ được thiết kế riêng và đánh giá rủi ro.

## 17. Theo dõi đồng bộ và xử lý lỗi mà không nhân đôi dữ liệu cá nhân

Đội vận hành cần biết sync thành công, thất bại, chậm hoặc xung đột. Điều này **không yêu cầu ghi toàn bộ payload**.

Ví dụ sự kiện telemetry giảm thiểu dữ liệu:

```json
{
  "event": "mobile_sync_batch",
  "schema_version": 1,
  "operation_count": 5,
  "acknowledged_count": 4,
  "conflict_count": 1,
  "duration_ms": 381,
  "network_category": "wifi",
  "result": "partial_success"
}
```

Có thể dùng mã tham chiếu kỹ thuật có giới hạn nếu cần đối chiếu lỗi, nhưng không nên ghi địa chỉ, ảnh, nội dung bản nháp, access token, khóa mã hóa, số điện thoại hoặc response body vào log/analytics. Mã ID ổn định vẫn có thể liên kết hoạt động cá nhân nên cần quản lý quyền, retention và phạm vi sử dụng.

**Không gửi dữ liệu analytics để “đo sync” khi người dùng đã từ chối mục đích không thiết yếu hoặc khi chính sách không cho phép.** Có thể cần tín hiệu kỹ thuật phục vụ an ninh/vận hành nhưng phải đánh giá riêng mục đích và cơ sở xử lý; không trộn với quảng cáo hoặc lập hồ sơ.

### Phân loại lỗi hiển thị cho người dùng

- **Mất mạng:** “Đã lưu trên thiết bị, đang chờ đồng bộ.”
- **Hết phiên/quyền:** “Cần xác thực lại để tiếp tục.” Không tự gửi bằng phiên khác.
- **Xung đột:** “Dữ liệu đã thay đổi trên hệ thống. Vui lòng xem lại.”
- **Hết thời hạn:** “Bản nháp đã quá hạn và không thể gửi.” Cần giải thích phù hợp và xử lý dữ liệu theo chính sách.
- **Lỗi dữ liệu:** thông báo đủ để sửa, không echo dữ liệu nhạy cảm lên màn hình hoặc log.

Tránh cho người dùng tin rằng giao dịch đã hoàn tất khi server chưa xác nhận. Đồng thời, không đưa dữ liệu nhạy cảm vào push notification hoặc màn hình khóa để báo lỗi sync.

## 18. Bảng rủi ro và biện pháp kiểm soát

| Kịch bản | Nguyên nhân | Biện pháp |
| --- | --- | --- |
| Mất điện thoại chứa danh sách khách hàng | Cache quá rộng, không mã hóa hoặc thiếu khóa ứng dụng | Lưu ít bản ghi, mã hóa dữ liệu nhạy cảm, dùng biện pháp bảo vệ phiên và thời hạn offline |
| Tài khoản B nhìn thấy cache tài khoản A | Dùng chung database/key hoặc không xóa khi đổi tài khoản | Phân vùng theo tài khoản và tenant, xóa/khóa dữ liệu cũ trước khi mở phiên mới |
| Thao tác offline khôi phục dữ liệu đã xóa | Không dùng tombstone/version và server áp dụng update cũ | Server kiểm phiên bản, trạng thái xóa và quyền hiện tại |
| Ảnh upload thất bại còn trong cache nhiều tháng | Thiếu TTL và job cleanup cho file tạm | Outbox có expiry, cleanup sau lỗi/crash và theo lịch |
| Đơn bị giao trùng khi retry | Server thiếu idempotency | Khóa thao tác theo phạm vi + lưu kết quả áp dụng một lần |
| Dữ liệu cá nhân vẫn có trong backup sau logout | Backup chứa DB/cache nhạy cảm | Phân loại backup, loại dữ liệu không cần và kiểm tra restore |
| Truy cập offline sau khi nhân viên nghỉ việc | Thiết bị chưa nhận lệnh thu hồi | Lease offline ngắn, giảm dữ liệu, bảo vệ khóa; từ chối trên server khi reconnect |
| Thông tin cá nhân lộ trong crash report | SDK ghi body/exception | Allowlist telemetry, redact từ nguồn, rà soát nhà cung cấp |
| Đồng bộ sai tenant | Dựa vào `tenant_id` do client gửi | Server ràng buộc quyền bằng danh tính và policy |
| Đồng bộ bị lỗi do đồng hồ thiết bị lệch | Dùng client timestamp cho thứ tự cập nhật | Dùng server version/ordering, không LWW mù quáng |
| Quá nhiều dữ liệu lưu sau khi nhiệm vụ xong | Không có trạng thái kết thúc và TTL | Chốt vòng đời, cleanup và audit việc xóa |
| File export sang ứng dụng khác | Dùng shared storage/share sheet mà không kiểm soát | Chỉ chia sẻ khi có hành động hợp lệ, thông báo rõ ranh giới kiểm soát |

Khi đánh giá biện pháp, nên xem **mức giảm thiểu dữ liệu ở nguồn** trước, rồi mới đến mã hóa/khóa/giám sát. Mã hóa không giải quyết việc thu thập hoặc lưu giữ sai mục đích.

## 19. Tình huống thực hành: nhân viên giao hàng làm việc khi mất mạng

### Bối cảnh

Một ứng dụng giao hàng có ba yêu cầu:

1. Nhân viên xem các điểm giao của ca hiện tại, kể cả khi mất kết nối.
2. Có thể đánh dấu `delivered` và chụp ảnh bàn giao khi tạm thời không có mạng.
3. Khi được phân công lại hoặc nghỉ việc, dữ liệu khách hàng không tiếp tục khả dụng trên thiết bị.

### Thiết kế gợi ý

**Bước 1 – Xác định phạm vi:** server chỉ đồng bộ những đơn được giao trong ca. Không tải lịch sử các đơn ngoài ca, ghi chú nhạy cảm không phục vụ giao hàng hoặc toàn bộ hồ sơ khách.

**Bước 2 – Chuẩn bị local store:** dữ liệu được phân vùng theo tài khoản/tenant, mã hóa phù hợp, có dấu thời điểm tải và hạn sử dụng. Ứng dụng hiển thị “dữ liệu cập nhật lần cuối” và cảnh báo khi cache đã cũ.

**Bước 3 – Nhập offline:** thay đổi trạng thái được ghi trong outbox dưới dạng `entity_ref + action + base_version`. Ảnh được lưu tạm trong vùng riêng được bảo vệ, tránh metadata không cần thiết, không tự sao chép vào thư viện ảnh nếu tác vụ không yêu cầu.

**Bước 4 – Đồng bộ:** khi kết nối và phiên hợp lệ, server kiểm nhân viên còn được giao đơn, kiểm phiên bản và idempotency. Chỉ sau khi ack mới chuyển UI thành “đã xác nhận” và dọn payload/file tạm theo chính sách.

**Bước 5 – Thu hồi/xóa:** khi ca kết thúc, lệnh thu hồi hoặc tombstone đến thiết bị khi online; khi offline, policy hạn chế thời gian tiếp tục xem. Logout/đổi tài khoản xóa cache và outbox thuộc phạm vi cũ theo chính sách; thao tác không còn hợp lệ không được tự tải lên bằng tài khoản mới.

**Bước 6 – Giám sát:** đo số lần retry, conflict và thời gian đồng bộ dưới dạng số liệu kỹ thuật, không gửi ảnh bàn giao hoặc địa chỉ khách hàng vào hệ thống telemetry.

### Quyết định khó

Nếu ảnh bàn giao chưa đồng bộ mà người dùng logout, giữ ảnh có thể cần để hoàn thành nghĩa vụ giao hàng nhưng cũng có nguy cơ dữ liệu thuộc tài khoản cũ còn lại trên thiết bị. Không nên chọn xử lý bằng một quy tắc mặc định cho mọi hệ thống. Cần xác định trước trong thiết kế nghiệp vụ: giữ tạm dưới vùng mã hóa được khóa và chỉ mở lại cho đúng tài khoản trong thời hạn ngắn, hay xóa và yêu cầu thao tác khác. Người dùng phải nhận thông báo rõ về trạng thái chưa hoàn tất và quy trình xử lý; không để ảnh tồn tại vô thời hạn.

## 20. Đánh giá tác động quyền riêng tư và quyền của chủ thể

Offline sync cần được xem xét trong quá trình đánh giá tác động quyền riêng tư (PIA/DPIA) khi loại dữ liệu, phạm vi xử lý hoặc rủi ro phù hợp với yêu cầu đánh giá. Một bộ câu hỏi thiết thực:

- Dữ liệu nào thực sự cần hoạt động khi offline? Có lựa chọn dùng ít trường hoặc tổng hợp hơn không?
- Những người nào có thể cầm thiết bị, dùng chung tài khoản, xem thông báo hoặc khôi phục backup?
- Dữ liệu offline tồn tại bao lâu, kể cả khi thiết bị không mở app hoặc mất mạng dài ngày?
- Điều gì xảy ra khi quyền bị thu hồi hoặc người dùng gửi yêu cầu xóa trong lúc thiết bị không kết nối?
- Outbox, file tạm, ảnh, cache, logs và SDK bên thứ ba có cùng chính sách retention không?
- Có nguy cơ liên kết vị trí, lịch sử di chuyển và thông tin cá nhân nhạy cảm từ dữ liệu offline không?
- Dữ liệu có thể bị sao chép ra ứng dụng khác hoặc hệ thống backup nào?
- Tổ chức có đủ khả năng kiểm tra việc xóa, thu hồi và kiểm thử restore không?

### Thực hiện quyền dữ liệu

**Quyền truy cập:** xác minh người yêu cầu và tìm dữ liệu thuộc phạm vi quyền ở hệ thống nguồn, dữ liệu offline được quản lý và các bên nhận khi áp dụng. Không mặc nhiên chuyển toàn bộ cache thiết bị cho người yêu cầu hoặc nhân viên xử lý thiếu quyền.

**Quyền chỉnh sửa:** sửa tại server và đồng bộ bản cập nhật đúng phiên bản; thiết bị offline có thể đang thấy giá trị cũ, do đó cần đánh dấu dữ liệu có thể không còn hiện hành. Không để dữ liệu cũ ghi đè bản đã chỉnh.

**Quyền xóa/hạn chế xử lý:** định vị bản sao trong cache/outbox/attachment và thiết kế cơ chế xóa, vô hiệu hóa hoặc giới hạn theo chính sách; xử lý ngoại lệ lưu giữ hợp lệ riêng. Khi thiết bị không kết nối, phải nói rõ giới hạn của việc xóa tức thời và có biện pháp giảm rủi ro từ trước.

**Thông báo minh bạch:** tài liệu quyền riêng tư và giao diện phù hợp nên cho biết app có thể lưu dữ liệu trên thiết bị để dùng offline, mục đích, nhóm dữ liệu, đối tác nhận khi đồng bộ, thời hạn hoặc tiêu chí lưu giữ và cách người dùng quản lý dữ liệu khi phù hợp.

## 21. Kiểm thử: chức năng đúng chưa đủ

Một bài kiểm thử offline nên kết hợp trạng thái mạng, phiên đăng nhập, quyền và vòng đời dữ liệu:

| Ca kiểm thử | Kết quả kỳ vọng |
| --- | --- |
| Mở ứng dụng lần đầu khi offline | Không giả định đã có quyền/dữ liệu; xử lý UX phù hợp |
| Đang đọc dữ liệu rồi mất mạng | Chỉ dữ liệu trong scope offline hợp lệ còn hiển thị; có nhãn trạng thái |
| Tạo thao tác khi offline | Lưu outbox tối thiểu, hiển thị chờ đồng bộ, dữ liệu được bảo vệ |
| Mạng đứt sau khi server áp dụng thao tác | Retry cùng operation không tạo hiệu ứng lặp |
| Hai thiết bị sửa một bản ghi | Server kiểm version, báo conflict và không làm mất dữ liệu âm thầm |
| Người dùng logout khi còn outbox | Không cho tài khoản khác truy cập hoặc gửi outbox của tài khoản cũ |
| Thiết bị đổi tenant hoặc tài khoản | Cache và key không trộn giữa các phạm vi |
| Quyền đọc bị thu hồi khi thiết bị offline | Client bị giới hạn theo lease/TTL; server từ chối khi reconnect |
| Server xóa bản ghi khi thiết bị offline | Tombstone hoặc resync xóa local; update cũ không phục hồi bản ghi |
| Cursor quá cũ hoặc snapshot bị restore | Buộc tái xác thực và tái đồng bộ theo quyền hiện tại |
| File upload bị crash ở giữa | File mồ côi có thể được phát hiện và dọn trong kỳ xử lý thích hợp |
| App uninstall/reinstall hoặc restore backup | Không hồi phục quyền, cache/secret đã hết hạn mà không xác minh |
| Thiết bị khóa màn hình/app chuyển nền | Không lộ thông tin nhạy cảm qua preview/notification theo chính sách |
| App bật crash report khi sync lỗi | Không gửi payload, khóa, địa chỉ hoặc ảnh nhạy cảm |
| Thiết bị lệch đồng hồ | Server version/expiry vẫn bảo vệ nghiệp vụ theo quy tắc |
| Quá hạn offline/outbox | Không tiếp tục gửi thao tác hết hạn; cleanup và thông báo rõ |
| Chuyển Wi-Fi sang mạng di động | Retry theo chính sách, không mất/nhân đôi thao tác |
| Dữ liệu hết TTL khi app chưa mở nhiều ngày | Dọn/khóa ngay khi app khởi động, không phụ thuộc duy nhất job nền |

Ngoài các kiểm thử trên, nên chạy kiểm thử với thiết bị thật trên những phiên bản Android/iOS được hỗ trợ, đánh giá backup và hành vi nền; thử tải file lớn, thiếu dung lượng, đổi múi giờ, clock skew, mạng chập chờn và phiên hết hạn. Kiểm thử quyền với ít nhất hai tài khoản/tenant để phát hiện rò rỉ chéo.

### Kiểm tra không đưa PII vào log

Có thể dùng dữ liệu thử nghiệm được gắn nhãn để xác minh log, crash report và telemetry không chứa email, điện thoại, địa chỉ, ảnh hay token. Không cần thu thập dữ liệu người dùng thật chỉ để thử cơ chế lọc.

## 22. Checklist thiết kế trước khi phát hành

- [ ] Có danh sách use case offline và mục đích được phê duyệt.
- [ ] Chỉ tải các bản ghi/trường cần thiết; giới hạn số lượng, phạm vi tenant và thời gian.
- [ ] Phân loại dữ liệu offline, dữ liệu tạm, outbox, attachment, cache và SDK.
- [ ] Thiết kế local store có quyền truy cập phù hợp, mã hóa dữ liệu nhạy cảm và quản lý khóa an toàn.
- [ ] Không lưu bí mật trong database/cache thông thường; không ghi token/PII vào log.
- [ ] Có quyết định backup cho từng loại dữ liệu; thử restore sau khi quyền thay đổi.
- [ ] Có cơ chế TTL/lease offline, dọn khi hoàn tất, crash, logout, đổi tài khoản và thu hồi quyền.
- [ ] Outbox có idempotency, trạng thái rõ, giới hạn retry, tuổi thọ và cleanup.
- [ ] Server xác thực/phân quyền mỗi lần sync, kiểm owner/tenant/field và phiên bản.
- [ ] Có cơ chế conflict, tombstone hoặc tái đồng bộ để tránh hồi sinh dữ liệu đã xóa.
- [ ] Response sync chỉ trả trường cần thiết; cursor không thay thế quyền truy cập.
- [ ] Có biện pháp chống lộ dữ liệu từ file tạm, ảnh, clipboard, notification, app preview và crash/analytics.
- [ ] Người dùng thấy rõ trạng thái “chờ đồng bộ”, “đã xác nhận”, “xung đột” hoặc “hết hạn”.
- [ ] Có quy trình phục vụ quyền truy cập, chỉnh sửa, xóa và thông báo minh bạch theo bối cảnh áp dụng.
- [ ] Đã xem xét đánh giá tác động quyền riêng tư và kiểm thử tình huống mất thiết bị, offline lâu ngày, thu hồi quyền, restore.

### Câu hỏi tự đánh giá

1. Nếu ứng dụng chỉ cần danh sách công việc trong ca hiện tại, vì sao không nên tải toàn bộ dữ liệu khách hàng của một tháng?
2. Vì sao file có tên “temporary” hoặc nằm trong cache của OS chưa chắc được xóa khi người dùng logout?
3. Khi server đã xử lý thành công nhưng mạng mất trước khi client nhận ack, làm thế nào tránh gửi tác vụ hai lần?
4. Vì sao cần version/tombstone khi một thiết bị offline lâu ngày gửi thay đổi cũ?
5. Những giới hạn nào khiến remote wipe không bảo đảm xóa ngay dữ liệu trên thiết bị bị mất?
6. Vì sao mã hóa local database vẫn không thay thế chính sách giảm lưu trữ, TTL và xử lý quyền của chủ thể?
7. Điều gì phải xảy ra với outbox, cache và khóa khi người dùng đổi sang một tài khoản khác trên cùng điện thoại?

## 23. Kết luận

**Đồng bộ offline** giúp ứng dụng di động hoạt động trong điều kiện mạng không ổn định, nhưng đồng thời đưa dữ liệu cá nhân ra khỏi phạm vi máy chủ vốn dễ quản lý tập trung. **Dữ liệu tạm** có thể tồn tại lâu ngoài dự kiến trong cache, outbox, ảnh, backup, log và SDK. Thiết kế an toàn cần bắt đầu từ mục đích hợp lệ, chỉ lưu phạm vi cần thiết, kiểm soát khóa và nơi lưu, xác thực quyền tại server, có version/idempotency, xử lý conflict và xóa bản sao đúng vòng đời.

Theo tinh thần **Privacy by Design**, ứng dụng cần minh bạch với người dùng về dữ liệu offline, thời hạn lưu, quyền và các giới hạn kỹ thuật khi thiết bị mất mạng. Không thể dựa vào mã hóa, nút logout hoặc lệnh xóa từ xa đơn lẻ để khẳng định toàn bộ dữ liệu đã được bảo vệ và xóa. Chỉ khi kết hợp **giảm thu thập, kiểm soát chia sẻ, thời hạn lưu, quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư**, trải nghiệm offline mới đáp ứng được cả yêu cầu vận hành và bảo vệ dữ liệu cá nhân.
