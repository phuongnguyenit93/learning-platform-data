# Lựa chọn chức năng cần hoạt động khi không có kết nối

## 1. Bài toán: “hỗ trợ ngoại tuyến” là một quyết định sản phẩm trước khi là quyết định kỹ thuật

Một kỹ thuật viên dùng ứng dụng **Sổ tay kiểm tra hiện trường** để đọc danh sách công việc, điền biên bản, chụp ảnh thiết bị và gửi kết quả cho quản lý. Trong tầng hầm hoặc khu vực sóng yếu, ứng dụng không thể liên lạc với máy chủ. Nếu chỉ hiện trang “Không có Internet”, kỹ thuật viên phải dừng công việc. Nhưng nếu cho phép mọi thao tác như **duyệt chi phí, xác nhận nghiệm thu cuối cùng hoặc xóa bản ghi máy chủ** khi offline, ứng dụng có thể đưa ra lời hứa mà backend chưa từng xác nhận.

Vậy câu hỏi đầu tiên không phải “nên dùng Room, Core Data hay WorkManager?”, mà là:

> **Người dùng cần hoàn tất phần nào của công việc khi không có kết nối; ứng dụng có thể cam kết điều gì ngay trên thiết bị và điều gì phải chờ máy chủ?**

Bài học thuộc chương **Thiết kế ngoại tuyến** trong module **MOBILE_APPLICATION_DEVELOPMENT** — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, làm việc với SDK gốc, vòng đời, quyền truy cập, lưu trữ offline và tác vụ nền, đồng thời cân nhắc giải pháp đa nền tảng khi phù hợp. Nội dung tập trung **lựa chọn tính năng cần chạy offline** bằng tiêu chí giá trị, rủi ro, dữ liệu, UX và khả năng vận hành; các ví dụ Kotlin/Swift dùng để minh họa cách thực thi quyết định đó, không thay bài toán sản phẩm bằng một framework.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **offline-first**, cache đọc, bản nháp local, hàng đợi thao tác, optimistic UI và tác vụ bắt buộc có máy chủ.
2. Từ hành trình người dùng, phân loại tính năng thành **cần chạy không mạng**, **chạy có giới hạn/chờ đồng bộ**, **phải trực tuyến** hoặc **chưa nên triển khai offline**.
3. Áp dụng **điều kiện loại trừ về an toàn/phân quyền** trước khi xếp hạng ưu tiên bằng tiêu chí kinh doanh và kỹ thuật.
4. Thiết lập **hợp đồng rõ** về dữ liệu có thể cũ, thời hạn hiệu lực, nguồn dữ liệu, quyền sửa và trạng thái server chưa xác nhận.
5. Chọn kiến trúc local source of truth, repository, outbox và sync phù hợp mà không làm UI phụ thuộc trực tiếp HTTP.
6. Đánh giá chi phí lưu trữ, pin, mạng, xung đột, bảo mật, nhiều tài khoản và khôi phục sau process death trên Android/iOS.
7. Thiết kế UX hiển thị **Đã lưu trên thiết bị / Chờ đồng bộ / Đã đồng bộ / Cần xử lý / Không rõ kết quả** chính xác.
8. Xây bộ tiêu chí nghiệm thu và ma trận kiểm thử khi rút mạng, khởi động lại, đổi tài khoản, đổi dữ liệu trên hai thiết bị.

### 1.2. Giả định cho ví dụ xuyên suốt

Ứng dụng có ba vai trò: **kỹ thuật viên**, **quản lý** và **dịch vụ máy chủ**. Kỹ thuật viên có thể được giao các phiếu kiểm tra trước khi rời văn phòng. Một phiếu gồm ID, vị trí công việc, mô tả, checklist, ảnh và trạng thái duyệt. Máy chủ chịu trách nhiệm quản lý quyền và kết quả duyệt cuối cùng.

Ví dụ dùng các mã **U-17**, **JOB-101**, **JOB-202**, **OP-501** và domain `api.example.org` chỉ để minh họa, **không phải dịch vụ thật hoặc thông tin người dùng**. Không có `SPECIAL_NOTE` hay `PRACTICE_CONTEXT` bổ sung trong đầu vào bài này; các số liệu dùng cho ma trận ưu tiên ở phần sau là **giả định học tập**, không phải số đo thị trường hoặc cam kết SLA.

## 2. “Không có kết nối” không chỉ là bật chế độ máy bay

Một ứng dụng không thể dựa vào một Boolean `isOnline` để quyết định mọi thao tác. Những hoàn cảnh sau khác nhau về nguyên nhân nhưng đều có thể khiến tính năng online không hoàn thành:

| Tình trạng | Có sóng / Wi-Fi? | Đến được API? | Hệ quả thiết kế |
|---|---|---|---|
| **Airplane mode** | Thường không có kết nối mạng dữ liệu. | Không. | Đọc local, lưu draft/outbox theo policy. |
| **Wi-Fi captive portal** | Có Wi-Fi. | Có thể không đến API/TLS. | Không báo “server đã lưu” chỉ vì Wi-Fi connected. |
| **DNS/TLS failure** | Có network link. | Không hoặc không an toàn. | Không bypass certificate validation để sync. |
| **Mạng cực chậm** | Có. | Timeout/response đến muộn. | Cần giới hạn chờ, retry/reconciliation, giữ dữ liệu local. |
| **Backend 5xx/429** | Có. | Server không phục vụ được thao tác. | Có thể cho local read, queue write phù hợp và backoff. |
| **401/403** | Có. | Server từ chối auth/quyền. | **Không phải offline**; không retry vô hạn, không tự vượt quyền. |
| **Network thay đổi khi đang gửi** | Chập chờn. | Có thể request đã đến server. | Kết quả thao tác ghi có thể **không xác định**. |
| **Ứng dụng bị hệ điều hành dừng** | Có thể có mạng. | Worker không chạy lúc đó. | Dữ liệu cần bền vững, không phụ thuộc coroutine/Task gắn màn hình. |

**Có kết nối mạng không đồng nghĩa có kết nối tin cậy tới máy chủ.** Android `ConnectivityManager` và iOS `NWPathMonitor` cung cấp tín hiệu đường truyền, nhưng **không chứng minh một giao dịch HTTP đã thành công**. Tương tự, offline-first không có nghĩa “cố thực hiện mọi thứ khi mạng tắt”, mà nghĩa là **thiết kế đúng trải nghiệm khi dữ liệu và năng lực máy chủ tạm không sẵn có**.

### 2.1. Các mức “offline” cần phân biệt

1. **Đọc không mạng:** hiển thị dữ liệu đã tải, có thể đã cũ; không cần tạo dữ liệu mới.
2. **Làm việc và lưu trên máy:** viết draft/chỉnh sửa local, bảo toàn qua app restart.
3. **Xếp hàng chờ đồng bộ:** giữ command/payload/operation ID trong outbox bền vững.
4. **Dùng chức năng có sẵn hoàn toàn trên thiết bị:** ví dụ điền checklist hoặc tìm trong cache, không cần server để hoàn tất về mặt local.
5. **Chức năng đòi máy chủ:** cấp quyền mới, xác thực giao dịch tài chính, đặt chỗ cạnh tranh, duyệt cuối hoặc thao tác chịu ràng buộc thời gian thực.

Một màn hình có thể chứa **các thành phần ở nhiều mức**. Ví dụ nội dung phiếu và checklist dùng offline, nhưng nút “Phê duyệt chính thức” phải online. Đừng áp một cờ `offlineEnabled` cho cả màn hình mà không phân loại từng hành động.

## 3. Bắt đầu từ hành trình người dùng, không từ danh sách endpoint

Giả sử người dùng U-17 thực hiện:

~~~text
Trước khi rời mạng ổn định:
  Đăng nhập -> Tải danh sách việc đã giao -> Tải chi tiết + mẫu checklist

Tại hiện trường (có thể hoàn toàn offline):
  Mở phiếu JOB-101 -> Đọc hướng dẫn
  -> Điền số đo -> Gắn ghi chú -> Chụp ảnh
  -> Lưu bản nháp -> Xem lại những việc chưa hoàn thành

Trở lại vùng có mạng:
  Đồng bộ bản nháp/ảnh -> Nhận xác nhận server
  -> Quản lý kiểm tra và phê duyệt trên server
~~~

**Một bước người dùng không đồng nghĩa một request HTTP.** “Xem checklist” có thể cần 3 API và 20 ảnh; “Lưu ghi chú” có thể là một transaction Room/SQLite; “Nộp biên bản” có thể là nhiều upload cộng một command finalization phải được máy chủ chấp nhận.

### 3.1. Lập bảng inventory theo *hành động*, không theo màn hình

| Hành động | Tần suất trong vùng mất mạng | Dữ liệu cần sẵn | Tác động nếu không làm được | Máy chủ có phải xác nhận ngay? |
|---|---|---|---|---|
| Xem các phiếu đã giao. | Cao | ID, mô tả, trạng thái, lịch sử cơ bản. | Không biết việc cần làm. | Không, nếu cache còn hiệu lực theo policy. |
| Đọc quy trình/checklist. | Cao | Bản tài liệu và phiên bản. | Không thể hoàn tất kiểm tra. | Thường không, trừ hướng dẫn có yêu cầu độ tươi nghiêm ngặt. |
| Tìm phiếu theo mã/từ khóa. | Cao | Chỉ mục local. | Mất thời gian tìm. | Không, nhưng phạm vi kết quả chỉ trong cache. |
| Điền số đo và ghi chú. | Cao | Schema form, draft, validation local. | Mất dữ liệu và phải nhập lại. | Không để **lưu cục bộ**; có để đồng bộ/xác nhận. |
| Chụp và gắn ảnh. | Trung bình/cao | Camera permission, file storage. | Không đủ minh chứng. | Không để giữ file local; cần server cho upload/chia sẻ. |
| Nộp biên bản hoàn tất. | Trung bình | Draft, ảnh, rule validation. | Chậm quá trình xác nhận. | **Có**, nếu “nộp” nghĩa là đã vào hệ thống. |
| Phê duyệt bởi quản lý. | Thấp ở hiện trường | Quyền mới nhất, version, chữ ký. | Quyết định sai khi quyền/phiếu đã đổi. | **Có**, nên online. |
| Xem bảng điều phối trực tiếp. | Thấp/trung bình | Dữ liệu từ nhiều nhân viên cập nhật liên tục. | Có thể dựa vào số liệu cũ. | Thường cần online hoặc gắn nhãn dữ liệu cũ rõ. |
| Đăng nhập tài khoản mới. | Tùy tình huống | Credential/identity provider. | Không thể xác minh danh tính mới. | Thường cần online. |
| Đăng xuất/khóa dữ liệu cục bộ. | Bất kỳ | Local session/storage. | Có nguy cơ lộ dữ liệu. | **Phải có hiệu lực local ngay**, remote revoke chờ kết nối. |

Nếu chỉ chấm “cần mạng hay không” ở mức **Trang chi tiết phiếu**, sẽ không nhìn thấy sự khác nhau giữa **đọc mô tả**, **sửa checklist** và **xác nhận nghiệm thu cuối cùng**.

### 3.2. Hỏi người dùng đúng câu hỏi

- Công việc nào xảy ra ở vùng mất mạng **thường xuyên** hoặc trong tình huống quan trọng?
- Nếu thao tác tạm không gửi được, người dùng có thể **hoàn tất phần local** và đi tiếp không?
- Có được phép sử dụng dữ liệu **cũ 1 giờ, 1 ngày hoặc một phiên bản**? Ai quyết định?
- Nếu hai thiết bị chỉnh cùng bản ghi, mất một chỉnh sửa có nghiêm trọng không?
- Nếu người dùng đăng xuất hoặc đổi tài khoản, dữ liệu đã nhập offline phải được **giữ riêng, khóa, xuất hay xóa**?
- Ai có quyền quyết định trạng thái **“đã hoàn thành/đã thanh toán/đã duyệt”**?
- Nếu pending data không sync được trong nhiều ngày, ai hỗ trợ người dùng xử lý?

Kết quả của bước này là **các năng lực người dùng có thể thực hiện**, không phải một danh sách thư viện.

## 4. Phân loại chức năng theo lời hứa có thể thực hiện

| Loại năng lực | Ví dụ | Cho phép ở chế độ offline | Điều kiện bắt buộc |
|---|---|---|---|
| **A — Đọc cache** | Danh sách phiếu, checklist đã tải. | Có. | Dữ liệu thuộc đúng tài khoản, có độ tươi/phiên bản rõ. |
| **B — Xử lý hoàn toàn trên thiết bị** | Tính tổng số đo, tìm cache, điền bản nháp. | Có. | Logic local đủ và không phụ thuộc quyền server mới. |
| **C — Lưu local, chờ sync** | Sửa ghi chú, ảnh, draft công việc. | Có, nhưng chưa hoàn tất trên server. | Storage bền vững, owner, outbox, conflict policy. |
| **D — Thao tác lạc quan có rủi ro thấp** | Đánh dấu một mục cá nhân đã xem. | Có thể, tùy product. | Dễ rollback/reconcile, UI nói rõ trạng thái pending. |
| **E — Yêu cầu server authority** | Duyệt cuối, chuyển tiền, đăng ký quyền. | Không được tuyên bố hoàn tất offline. | Server xác thực, phân quyền, kiểm tra cạnh tranh/transaction. |
| **F — Phụ thuộc nguồn thời gian thực** | Giá/khả dụng/chỉ dẫn khẩn cấp mới nhất. | Chỉ xem bản cache có cảnh báo, hoặc không. | Freshness và quy định an toàn nghiêm ngặt. |

**Đừng nhầm C với E.** Một lệnh “gửi nộp” có thể được **xếp hàng offline**, nhưng hành động nghiệp vụ “đã được tiếp nhận/đã được phê duyệt” chỉ đúng sau khi server xác nhận. Có thể hiển thị `“Đã lưu yêu cầu nộp — đang chờ gửi”`, không hiển thị `“Đã nộp thành công”`.

### 4.1. Bốn kết quả quyết định cho backlog

1. **OFFLINE_REQUIRED:** phải có để không gián đoạn hành trình cốt lõi; đưa vào phạm vi release.
2. **OFFLINE_LIMITED:** cho phép đọc/draft/queue nhưng hiện giới hạn và chờ server; ưu tiên theo nguồn lực.
3. **ONLINE_REQUIRED:** chức năng chỉ được phép hoàn tất khi server đồng ý; UI cần giải thích và có đường chờ/làm sau.
4. **DEFER:** chưa đủ lợi ích hoặc chưa có policy về dữ liệu/xung đột/bảo mật; không hứa offline khi chưa thiết kế.

Phân loại có thể thay đổi theo **vai trò và dữ liệu**. Kỹ thuật viên có thể đánh dấu checklist local, quản lý không được phê duyệt final offline. Một tài liệu hướng dẫn thông thường có thể lưu cache lâu hơn bảng hướng dẫn an toàn thay đổi theo từng giờ.

### 4.2. Dấu hiệu không nên cho phép một thao tác hoàn tất offline

- Quyết định cần **nguồn sự thật đang thay đổi trên máy chủ** và sai lệch có hậu quả cao.
- Bắt buộc xác minh **quyền hiện tại, số dư, tồn kho, quota hoặc khóa cạnh tranh** tại thời điểm thao tác.
- Ký nhận pháp lý hoặc giao dịch không thể hoàn tác dễ dàng mà product chưa có cơ chế giải quyết.
- Không có **định danh thao tác, cách retry an toàn hoặc backend reconciliation**.
- Không có cơ chế đáp ứng luật riêng tư, lưu trữ bí mật hoặc thu hồi quyền trong giới hạn đã cam kết.
- Người dùng không thể phân biệt trạng thái pending với được máy chủ chấp nhận.

Trong các tình huống đó, thiết kế tốt là **cho phép chuẩn bị thông tin offline** và **giữ bước xác nhận cuối ở online** thay vì bỏ toàn bộ trải nghiệm.

## 5. Áp dụng điều kiện loại trừ trước khi tính điểm ưu tiên

Nếu chỉ cho điểm lợi ích “chức năng nào dùng nhiều nhất”, một thao tác tài chính có thể xếp hạng cao và bị triển khai offline thiếu bảo đảm. Dùng **hai bước**, trong đó các điều kiện rủi ro là **cửa kiểm soát** chứ không phải vài điểm trừ nhỏ.

### 5.1. Cửa G0 — có thể cam kết an toàn không?

Trả lời **Có/Không/Chưa rõ** cho từng chức năng:

- **G0.1:** Có dữ liệu local đủ để xử lý và kiểm tra input hợp lệ không?
- **G0.2:** Có quyền sử dụng local theo chính sách account/device và bảo vệ dữ liệu không?
- **G0.3:** Nếu server khác trạng thái local, có policy **xung đột, hoàn tác hoặc yêu cầu người dùng giải quyết** không?
- **G0.4:** Nếu gửi lại request sau timeout, có cách **idempotency/tra cứu trạng thái** không?
- **G0.5:** UI có thể nói chính xác **đã lưu cục bộ** hay **đã được máy chủ chấp nhận** không?
- **G0.6:** Lưu trữ/ảnh/outbox có hạn mức, cleanup và xử lý process death không?

Nếu câu trả lời bắt buộc là **Không** hoặc **Chưa rõ** cho một tính năng có tác động cao, **không cho phép hoàn tất offline**, kể cả khi rất được người dùng mong đợi. Có thể tách “soạn yêu cầu” thành tính năng offline riêng và giữ “thực thi” online.

### 5.2. Cửa G1 — việc dùng dữ liệu cũ có được phép?

Đối với chức năng đọc: xác định **thời hạn dùng cache**, phiên bản tài liệu, phạm vi tài khoản và độ nghiêm trọng nếu dữ liệu đổi. Một ảnh kỹ thuật đã tải có thể dùng được nhiều ngày; danh sách người được phép truy cập một khu vực nguy hiểm có thể cần xác minh mới ngay.

Đối với chỉnh sửa: xác định **version/revision** của bản ghi lúc user bắt đầu sửa. Nếu revision đã đổi ở server, cần merge/đối chiếu thay vì tự tuyên bố bản local là bản đúng.

### 5.3. Cửa G2 — backend có hợp tác không?

Một tính năng “offline write” không chỉ là cài database ở client. Nếu backend không cung cấp ID ổn định, revision/ETag, API idempotency hoặc rule conflict thích hợp, có những thao tác **không thể đồng bộ an toàn** khi request bị mất ACK hoặc dữ liệu thay đổi đồng thời. Hãy nêu sự phụ thuộc này trong backlog trước khi cam kết thời gian phát hành.

## 6. Chấm điểm ưu tiên sau khi vượt các cửa an toàn

Khi đã loại trừ những lời hứa không an toàn, cần chọn **chức năng nào có giá trị nhất trong thời gian phát triển hữu hạn**. Dùng một bảng điểm minh bạch để đội sản phẩm, mobile, backend, bảo mật và QA có thể phản biện.

### 6.1. Năm tiêu chí minh họa

Mỗi tiêu chí chấm từ **1 đến 5**; các hệ số dưới đây chỉ là giả định để luyện tư duy, không phải công thức tiêu chuẩn của ngành:

| Ký hiệu | Câu hỏi | Điểm cao nghĩa là |
|---|---|---|
| **V** — giá trị khi offline | Người dùng sẽ mất bao nhiêu giá trị nếu thiếu tính năng? | Tác động cao, chặn công việc quan trọng. |
| **O** — mức độ cần offline | Chức năng thường được dùng khi không có mạng đến đâu? | Sử dụng nhiều trong vùng mất mạng. |
| **F** — khả thi kỹ thuật | Dữ liệu/cache/SDK/backend đã hỗ trợ đến đâu? | Dễ triển khai và kiểm chứng hơn. |
| **R** — rủi ro | Sai trạng thái, dữ liệu cũ, quyền, xung đột gây hại mức nào? | **Rủi ro cao**, làm giảm điểm. |
| **C** — chi phí | Lưu trữ, sync, test, UX, migration và support tốn bao nhiêu? | **Chi phí cao**, làm giảm điểm. |

Một điểm xếp hạng để thảo luận:

\[
P = 3V + 2O + 2F - 3R - 2C.
\]

Đây là **heuristic**, không phải mô hình dự đoán ROI. Một tính năng không vượt G0/G1/G2 **không được “cứu” nhờ điểm cao**. Điểm chỉ giúp so sánh các lựa chọn đủ điều kiện khi nguồn lực hạn chế.

### 6.2. Ví dụ chấm điểm cho Sổ tay kiểm tra hiện trường

| Tính năng | V | O | F | R | C | Điểm P | Nhận định sau kiểm soát |
|---|---:|---:|---:|---:|---:|---:|---|
| Xem phiếu đã tải. | 5 | 5 | 5 | 1 | 2 | **28** | **Ưu tiên P0** nếu cache được phép sử dụng. |
| Tìm kiếm trong phiếu local. | 4 | 4 | 4 | 1 | 2 | **21** | **P0/P1** theo quy mô danh sách. |
| Điền và lưu bản nháp. | 5 | 5 | 4 | 2 | 3 | **21** | **P0**, kèm bền vững và account owner. |
| Chụp ảnh, giữ file local. | 4 | 4 | 3 | 2 | 4 | **12** | **P1**, có quota/permission/cleanup. |
| Xếp hàng upload/submit request. | 4 | 4 | 3 | 3 | 4 | **9** | **P1/P2**, cần backend idempotency. |
| Phê duyệt nghiệm thu cuối. | 5 | 1 | 1 | 5 | 5 | **−6** | **ONLINE_REQUIRED**, không qua G0. |
| Bảng điều phối thời gian thực. | 3 | 2 | 2 | 4 | 4 | **−3** | **Online**, chỉ xem cache nếu gắn nhãn stale. |

Ví dụ tính điểm đọc phiếu: `3×5 + 2×5 + 2×5 − 3×1 − 2×2 = 28`. Các điểm trong bảng là **giả định minh họa**, không phải đo từ người dùng. Nếu tại nơi làm việc ảnh là bằng chứng bắt buộc, điểm V của ảnh phải tăng và có thể cần lên **P0** dù chi phí cao.

### 6.3. Đừng biến điểm số thành lời hứa tự động

Với một ứng dụng có quy định an toàn, mục **hướng dẫn xử lý sự cố** có thể có điểm V=5 nhưng **không được hiển thị bản cũ** khi quy trình đã bị thu hồi. Khi ấy có thể triển khai **cache có phiên bản, thời hạn dùng và cơ chế khóa** hoặc giữ tính năng online. Nếu không có data governance để xác định độ tươi, phải đặt trạng thái **DEFER/ONLINE_REQUIRED**, không mở cache bằng mọi giá.

### 6.4. Các câu hỏi giúp điều chỉnh điểm

1. Tần suất offline đến từ **dữ liệu thực tế thiết bị** hay chỉ phỏng đoán?
2. Chức năng dành cho **mọi user** hay chỉ nhóm nhân viên thường ở vùng sóng yếu?
3. Chi phí backend để hỗ trợ revision/outbox có cao hơn chi phí mobile?
4. Có ràng buộc SLA, pháp lý, lưu trữ hoặc thiết bị dung lượng thấp?
5. Sau khi phát hành, team có khả năng xử lý **pending bị kẹt/conflict** hay không?

Nên ghi lại **lý do** chọn hoặc hoãn một tính năng, không chỉ xếp hạng. Khi có dữ liệu pilot, chấm lại và đổi ưu tiên thay vì giữ bảng giả định ban đầu.

## 7. Chia phạm vi triển khai theo lát cắt trải nghiệm

Một roadmap có thể làm như sau:

| Lát cắt | Chức năng người dùng nhìn thấy | Nền tảng kỹ thuật | Tiêu chí “xong” |
|---|---|---|---|
| **P0 — Không mất công việc** | Xem phiếu đã tải, điền form, lưu draft, đóng/mở lại app vẫn còn. | Download có chủ đích, Room/SQLite/Core Data/SwiftData thích hợp, local IDs, transaction. | Airplane mode vẫn hoàn tất draft, không mất dữ liệu sau process recreation. |
| **P1 — Biết chờ và đồng bộ** | Nhìn thấy pending, retry, gửi ảnh/nội dung khi có điều kiện; không ghi trùng. | Outbox, worker/scheduler, operation ID, idempotency, server status. | Mất ACK sau commit không tạo bản ghi thứ hai; UI không báo “đã gửi” sớm. |
| **P2 — Giải quyết thay đổi phức tạp** | Conflict UI, nhiều thiết bị, bulk download/prefetch, audit. | Revision/ETag, conflict policy, compaction, telemetry. | Hai thiết bị sửa cùng phiếu không âm thầm mất dữ liệu. |
| **Luôn online** | Phê duyệt cuối, quyền mới, thông tin real-time. | Authorization/transaction server. | Không có đường offline bypass validation/approval. |

**P0 phải tự đứng được.** Nếu roadmap có một nút “Lưu bản nháp” chỉ thay text trên màn hình mà không ghi xuống storage, đó chưa phải offline capability hoàn chỉnh. Ngược lại, nếu sản phẩm chưa cho phép gửi offline an toàn, P0 vẫn có thể giúp người dùng giữ được công việc và nộp thủ công khi có mạng.

### 7.1. Lợi ích của triển khai theo lát cắt

- Kiểm thử ít trạng thái hơn ở release đầu.
- Không tạo expectation “đã đồng bộ” khi sản phẩm mới chỉ có local save.
- Backend có thời gian bổ sung API revision/idempotency.
- Có thể đo tỷ lệ lưu draft offline trước khi quyết định đầu tư vào upload nền/giải quyết conflict.
- Cắt giảm phạm vi mà vẫn bảo vệ **giá trị người dùng cốt lõi**.

## 8. Data inventory: muốn chạy offline phải biết dữ liệu nào được phép mang theo

Một feature offline không chỉ cần “có database”. Cần xác định **dữ liệu sẽ nằm trên thiết bị, kích thước, tuổi đời, chủ sở hữu, chính sách xóa và mức độ nhạy cảm**.

| Dữ liệu | Mục đích local | Có thể cũ đến đâu? | Đường cập nhật | Ràng buộc bảo vệ |
|---|---|---|---|---|
| Danh sách phiếu U-17 đã giao. | Điều hướng, chọn công việc. | Theo kỳ tải/policy. | Prefetch hoặc refresh online. | Partition theo account/workspace; khóa khi logout. |
| Chi tiết JOB-101. | Đọc quy trình. | Theo revision/TTL được duyệt. | GET theo ID, invalidation theo version. | Không dùng cache nếu quyền bị thu hồi và policy cấm. |
| Form schema/checklist. | Render input offline. | Theo version của mẫu. | Tải kèm phiếu/metadata. | Dữ liệu nhập theo schema version; migration rõ. |
| Bản nháp số đo/ghi chú. | Không mất công việc. | Không phải cache server; là **dữ liệu do user tạo**. | Transaction local, sau đó sync. | Encryption/backup/retention theo policy, không xóa vì cache TTL. |
| Ảnh hiện trường. | Chứng cứ đính kèm. | Giữ đến khi nộp/retention policy. | Local file + metadata, upload sau. | Quota, bảo vệ đường dẫn, quyền truy cập, cleanup. |
| Outbox command. | Đồng bộ an toàn. | Giữ đến khi ACK/conflict/hủy hợp lệ. | Worker/reconciliation. | Operation ID, frozen payload, owner và retry metadata. |
| Token/session. | Phân quyền dữ liệu local và gọi API. | Không dùng token hết hạn để “giả server ACK”. | Auth/session coordinator. | Secure storage; không copy vào record DB/log. |
| Giá/kho/duyệt thời gian thực. | Không được tự quyết định final. | Thường cần xác minh online. | Server. | Không trình bày như số liệu được bảo đảm khi offline. |

### 8.1. Phân biệt cache với dữ liệu người dùng chưa đồng bộ

**Cache** của GET có thể được tải lại từ server nếu bị xóa. Một bản nháp đã được người dùng tạo **có thể chỉ tồn tại trên thiết bị** và chưa có bản sao server. Không áp chính sách “xóa cache sau 7 ngày” cho bản nháp chưa sync hoặc file ảnh đang chờ upload. Cần có loại dữ liệu và lifecycle riêng.

### 8.2. Data staleness phải được nhìn thấy

Một màn hình có thể ghi:

~~~text
JOB-101 — Đang xem bản đã tải
Cập nhật gần nhất trên thiết bị: 14/12/2026 16:20
Trạng thái: Chưa thể xác minh dữ liệu mới từ máy chủ
~~~

Đây là **chuỗi minh họa định dạng**, không chứng minh dữ liệu vẫn hợp lệ. Nếu tài liệu hết hiệu lực hoặc yêu cầu xác minh online trước thao tác quan trọng, UI phải chặn hành động đó và giải thích. Không coi đồng hồ thiết bị là nguồn tin hoàn hảo khi tính expiry; server revision/expiry và policy phải được thiết kế phù hợp.

### 8.3. Phiên bản dữ liệu và schema

Nếu JOB-101 dùng checklist `schemaVersion=3` nhưng sau đó server phát version 4, draft version 3 phải được xử lý rõ: cho tiếp tục theo phiên bản cũ được chấp nhận, yêu cầu migration, hoặc bắt user kiểm tra lại trường mới. **Không tự map dữ liệu theo vị trí mảng** rồi đẩy số đo vào trường khác sau migration.

## 9. Kiến trúc tối thiểu: UI không tự chọn ngẫu nhiên local hay remote

Một kiến trúc offline-first phổ biến:

~~~mermaid
flowchart TB
    UI[Android UI / iOS UI] --> STATE[ViewModel / state holder]
    STATE --> USE[Use case / repository interface]
    USE --> REPO[OfflineFirstRepository]
    REPO --> LOCAL[(Local DB: Room / SQLite / Core Data)]
    REPO --> FILES[Private files: ảnh/draft]
    REPO --> OUTBOX[(Durable outbox)]
    REPO --> REMOTE[Remote data source / API client]
    REMOTE --> SERVER[Authenticated backend]
    SERVER --> REMOTE
    REMOTE -->|Reconcile theo version, transaction| LOCAL
    OUTBOX --> SYNC[Sync coordinator / worker]
    SYNC --> REMOTE
    LOCAL -->|Observer / stream| REPO
    REPO --> STATE
~~~

Ở nhiều chức năng đọc ngoại tuyến, **database local là nguồn dữ liệu UI quan sát được (local source of truth)**, còn network refresh cập nhật database theo transaction. UI nhận **domain models và trạng thái refresh/sync**, không trộn một list từ HTTP với list từ Room/SwiftData rồi append trực tiếp.

Các tầng có thể gộp khi ứng dụng nhỏ; điều quan trọng là **trách nhiệm**: domain không biết Retrofit/URLSession, API client không biết Compose/SwiftUI, UI không xử lý conflict và không tự lưu access token vào bản nháp.

### 9.1. Data source theo use case

| Năng lực | Local data source | Remote data source | Repository quyết định |
|---|---|---|---|
| Xem danh sách. | Query phiếu theo U-17. | Refresh list/revisions. | Có cache thì hiển thị; gắn nhãn freshness. |
| Tìm trong phiếu. | Search local (index). | Search server khi online nếu cần tất cả dữ liệu. | Nêu rõ phạm vi “đã tải” khi offline. |
| Lưu draft. | Insert/update transaction. | Không cần lập tức. | Trả local save result, không nói server synced. |
| Nộp yêu cầu. | Outbox command + metadata. | POST có idempotency khi đủ điều kiện. | Queued → sending → synced/uncertain/conflict. |
| Duyệt final. | Có thể lưu form chuẩn bị. | Server authorization/transaction. | Không đổi trạng thái “đã duyệt” trước ACK. |

### 9.2. Source of truth khác nhau theo từng loại dữ liệu

Đối với **bản nháp của người dùng** trước khi sync, local DB là nguồn sự thật của **nội dung trên thiết bị**. Đối với **kết quả phê duyệt hoặc quyền truy cập hiện tại**, server là nguồn sự thật nghiệp vụ. Nói “database local là source of truth” không có nghĩa local được tự ghi đè mọi kết quả authoritative từ backend.

### 9.3. Các ID không thể thay thế lẫn nhau

- `localId`: định danh bản ghi chỉ mới có trên thiết bị.
- `serverId`: định danh bản ghi sau khi server tạo/xác nhận.
- `operationId`/idempotency key: định danh **một ý định gửi** có thể retry.
- `revision`/ETag: định danh phiên bản dữ liệu để phát hiện xung đột.
- `accountId`/`tenantId`: owner của dữ liệu và thao tác.

**Không lấy nội dung/title làm ID cho operation.** Hai bản ghi có thể trùng tiêu đề nhưng là hai ý định khác nhau. Một operation retry phải giữ **cùng key và payload trong phạm vi hợp đồng server**.

## 10. Chọn và thiết kế chức năng đọc ngoại tuyến

### 10.1. Ba chiến lược đọc có thể lựa chọn

| Chiến lược | Hoạt động | Phù hợp | Rủi ro |
|---|---|---|---|
| **Cache-first + refresh** | Hiện cache, cố làm mới khi có mạng. | Danh sách/chi tiết cần phản hồi nhanh. | Cache cũ cần gắn nhãn. |
| **Local-only khi offline, online-first khi có mạng** | Ưu tiên request server khi online, fallback local khi lỗi phù hợp. | Một số màn hình ít thay đổi. | UI dễ nhấp nháy, phức tạp hơn khi reconcile. |
| **Local source of truth + sync** | UI luôn quan sát DB; refresh ghi vào DB. | Offline-first dài hạn, nhiều màn hình dùng chung. | Cần migration, invalidation và merge chính xác. |

Đối với Sổ tay kiểm tra hiện trường, cách thứ ba thường hữu ích: khi offline người dùng vẫn mở JOB-101 đã tải; khi refresh về, repository cập nhật DB và observer phát bản mới cho UI. Nhưng **không phải mọi feature đều cần Room/Core Data ngay** — nội dung public nhỏ, ít thay đổi có thể dùng HTTP cache với policy rõ.

### 10.2. Chủ động chuẩn bị dữ liệu khi còn mạng

Một ứng dụng không thể đọc offline dữ liệu **chưa từng có trên thiết bị**. Có thể chọn:

- Tải danh sách và chi tiết công việc được giao khi user **bấm “Chuẩn bị làm ngoại tuyến”**.
- Prefetch dữ liệu thuộc lịch làm việc hôm nay theo quyền và quota, khi có mạng phù hợp.
- Hiển thị **mức độ hoàn thành tải** từng phiếu: metadata đã có, checklist đã có, ảnh/tài liệu đính kèm chưa có.
- Hạn chế tải toàn bộ ảnh/video không cần thiết khi dùng mạng di động hoặc thiết bị ít dung lượng.
- Không giả định **background scheduler sẽ chạy đúng giờ** trước khi người dùng xuống tầng hầm.

Một nhãn hữu ích là **“Sẵn sàng ngoại tuyến: 8/10 phiếu, còn 2 phiếu thiếu tài liệu”** khi các số được xác định từ dữ liệu thật của local store. Không báo 100% nếu chỉ tải danh sách ID nhưng chưa tải checklist bắt buộc.

### 10.3. Tìm kiếm offline có phạm vi

Search local chỉ tìm được các bản ghi **đã cache**, không thay tìm kiếm toàn server. UI nên ghi `“Tìm trong phiếu đã tải”` khi offline. Nếu người dùng không thấy JOB-202, đừng hiển thị kết luận chắc chắn “không tồn tại” khi dữ liệu local chưa được tải đầy đủ.

### 10.4. Xóa/invalidate cache khi quyền thay đổi

Một user có thể mất quyền với một phiếu từ server trong khi bản cache vẫn còn. **Backend tiếp tục enforce authorization cho mọi API**; local access phải theo offline capability policy. Với dữ liệu nhạy cảm, có thể yêu cầu revalidation định kỳ, khóa cache theo account, hoặc không cho offline hoàn toàn. Xóa local cache ngay khi có tín hiệu quyền thay đổi **không khôi phục dữ liệu đã lộ**, nên data minimization và quyền phân vùng phải được thiết kế ngay từ đầu.

## 11. Chọn chức năng ghi ngoại tuyến: lưu thành công ở đâu?

Trong một biểu mẫu offline, **“Lưu”** và **“Nộp”** là hai cam kết khác nhau:

| Hành động người dùng | Cam kết có thể đưa ra khi offline | Điều chưa thể cam kết |
|---|---|---|
| **Lưu bản nháp** | Dữ liệu được ghi vào local database/file và có thể mở lại trên thiết bị. | Người khác đã thấy dữ liệu trên server. |
| **Xếp hàng gửi** | Một operation đã được ghi bền vững trong outbox. | Máy chủ đã nhận hoặc chấp nhận nó. |
| **Đang gửi** | Worker đang thử gửi khi điều kiện cho phép. | Thành công nếu network request đang treo. |
| **Đã được server xác nhận** | Có response/tra cứu đáng tin theo contract xác nhận operation. | Không có xung đột nào trong tương lai. |
| **Có xung đột** | Local operation và server state chưa thể tự hợp nhất đúng policy. | Dữ liệu local đã thắng hoặc đã được duyệt. |
| **Không rõ kết quả** | Client không có ACK chắc chắn, ví dụ timeout sau commit. | Server chắc chắn chưa tạo gì. |

### 11.1. Vấn đề của nút “Nộp” khi offline

Nếu product muốn người dùng “nộp” dù không có mạng, đổi UX thành hai hành động hoặc hai trạng thái rõ:

~~~text
Lưu vào thiết bị
  → Lưu bản nháp thành công (local)
  → Yêu cầu nộp được xếp hàng (queued)
  → Đang đồng bộ (sending)
  → Máy chủ xác nhận đã nhận (server acknowledged)
  → Chờ quản lý duyệt (awaiting approval)
  → Đã duyệt (approved by server)
~~~

**Không dùng một Boolean `isSubmitted`** cho tất cả các bước này. Nếu server chỉ trả HTTP `202 Accepted` để đưa việc vào hàng đợi server, `202` có thể chỉ có nghĩa **đã nhận để xử lý**, chưa phải đã hoàn tất nghiệp vụ.

### 11.2. State machine outbox minh họa

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT_LOCAL: Ghi transaction local
    DRAFT_LOCAL --> QUEUED: User chọn gửi
    QUEUED --> SENDING: Có điều kiện đồng bộ + credential hợp lệ
    SENDING --> SYNCED: Server ACK đúng operation ID
    SENDING --> UNKNOWN: Timeout / mất ACK sau request
    SENDING --> RETRYABLE: Lỗi tạm thời chắc chắn theo contract
    SENDING --> CONFLICT: Revision/membership xung đột
    SENDING --> REJECTED: Validation/permission bị từ chối
    RETRYABLE --> QUEUED: Backoff hết hạn
    UNKNOWN --> SENDING: Status lookup hoặc retry cùng operation
    CONFLICT --> DRAFT_LOCAL: User giải quyết, tạo revision/intent mới
    REJECTED --> DRAFT_LOCAL: User chỉnh nội dung theo policy
    SYNCED --> [*]
~~~

`UNKNOWN` ở đây là **trạng thái kết quả gửi không xác định**, không phải lỗi sinh trắc học hay tính trạng mạng. Cần tra cứu trạng thái hoặc retry với **cùng operation key và cùng payload** nếu backend bảo đảm idempotency trong thời hạn liên quan. Không tự tạo key mới chỉ vì không thấy response.

### 11.3. Outbox và dữ liệu phải nhất quán trong transaction

Khi user lưu/chọn gửi, một thao tác local nên:

1. Ghi bản nháp/đánh dấu thay đổi local với stable local ID.
2. Ghi **outbox command** gồm operation ID mới của **ý định đó**, account/tenant, loại operation, payload/version bất biến và trạng thái pending.
3. Commit cả hai trong **cùng transaction** (đối với file ảnh phải có bước quản lý lifecycle file/metadata để tránh mất tham chiếu).
4. Chỉ sau local commit, UI mới báo **“Đã lưu trên thiết bị”** hoặc **“Đã xếp hàng”**.

Nếu DB cập nhật note nhưng outbox insert thất bại, app không thể hứa dữ liệu sẽ được sync. Nếu outbox insert thành công mà note metadata chưa lưu, worker có thể gửi một operation không có dữ liệu nguồn. **Atomic local persistence** giải quyết khoảng hở này.

### 11.4. Sửa bản nháp sau khi đã enqueue

Ví dụ `OP-501` chứa draft revision 3. Khi user sửa tiếp thành revision 4, có hai policy khác nhau:

- **Frozen operation:** giữ OP-501/payload revision 3; thay đổi mới tạo OP-502/revision 4 hoặc chỉ enqueue sau khi OP-501 được reconcile. Cần kiểm tra ordering và preconditions.
- **Coalescing trước khi gửi:** nếu OP-501 **chưa được dispatch**, repository có thể thay thế bằng payload mới theo một transaction và tạo/điều chỉnh operation identity **theo hợp đồng**. Một khi đã có thể đến server, không được tái sử dụng cùng idempotency key với payload khác.

Không cho worker âm thầm đọc **nội dung mutable mới nhất** của bản nháp trong khi vẫn gửi operation key cũ vốn gắn với payload cũ. Điều đó phá idempotency fingerprint, gây duplicate hoặc lỗi `422` tùy backend.

## 12. Đồng bộ không chỉ là “có mạng thì POST”

### 12.1. Luồng đồng bộ một operation

~~~mermaid
sequenceDiagram
    participant User as Kỹ thuật viên
    participant UI as App UI
    participant DB as Local DB + outbox
    participant Worker as Sync coordinator
    participant API as Backend
    User->>UI: Lưu biên bản và yêu cầu gửi
    UI->>DB: Transaction draft + OP-501 QUEUED
    DB-->>UI: Local commit thành công
    UI-->>User: Đã lưu trên thiết bị, chờ gửi
    Worker->>DB: Claim OP-501 của U-17
    Worker->>API: POST(command, idempotency=OP-501)
    alt Server xác nhận
        API-->>Worker: 2xx + serverId/revision
        Worker->>DB: Transaction update SYNCED + mapping IDs
        DB-->>UI: Quan sát trạng thái mới
        UI-->>User: Đã đồng bộ
    else Timeout sau khi server có thể đã commit
        API--xWorker: Không có ACK đáng tin
        Worker->>DB: OP-501 UNKNOWN
        UI-->>User: Chưa xác định kết quả; đang kiểm tra
        Worker->>API: Tra cứu/retry cùng OP-501 theo contract
    else Server báo conflict
        API-->>Worker: Conflict/revision mismatch
        Worker->>DB: OP-501 CONFLICT, giữ draft
        UI-->>User: Cần giải quyết xung đột
    end
~~~

Không có đường “worker gửi request một lần” đủ để bảo đảm **exactly once** qua mạng. Process có thể chết giữa server commit và local ACK; vì vậy worker/HTTP client có thể gửi hơn một lần. **Hiệu ứng nghiệp vụ nhiều nhất một lần theo operation** cần được **backend hỗ trợ** bằng idempotency/transaction/unique constraint, với phạm vi và TTL được công bố.

### 12.2. Hợp đồng backend tối thiểu cho offline writes

| Khả năng backend | Lý do |
|---|---|
| Stable server IDs. | Reconcile local record và server record. |
| Operation ID/idempotency key theo account/endpoint. | Retry cùng intent khi mất ACK không sinh trùng. |
| Payload fingerprint/key reuse rule. | Key cũ với payload khác phải bị từ chối, không ghi đè im lặng. |
| Revision/ETag hoặc optimistic concurrency. | Phát hiện hai thiết bị chỉnh cùng bản ghi. |
| Status query hoặc replay result. | Tra cứu operation UNKNOWN, đặc biệt với thao tác ghi quan trọng. |
| Auth/authorization cho mỗi operation. | Không dùng dữ liệu U-17 bằng token U-28. |
| Error contract có mã máy đọc được. | Phân biệt validation/permission/conflict/transient. |
| Retention/TTL của key rõ. | Client không retry mù sau khi registry hết hạn. |

Nếu backend không có khả năng tương ứng, backlog phải ghi **dependency**; tránh chỉ thêm WorkManager/BackgroundTasks rồi tuyên bố “offline sync xong”.

### 12.3. Phân loại response để quyết định retry

| Kết quả | Hành động phù hợp |
|---|---|
| Không có Internet trước khi gửi. | Giữ QUEUED, không spam. |
| Timeout/connection reset trong hoặc sau POST. | Có thể **UNKNOWN**; tra cứu/retry **cùng operation ID**, không kết luận chưa commit. |
| HTTP 200/201 với server ID theo contract. | Reconcile và chuyển SYNCED. |
| HTTP 202 Accepted. | Có thể chuyển SERVER_PROCESSING, tiếp tục status tracking; không khẳng định nghiệp vụ hoàn tất. |
| HTTP 401. | AuthCoordinator refresh theo policy; giữ owner U-17, không dùng token tài khoản khác. |
| HTTP 403. | Permission denied; dừng retry tự động cho operation đó, bảo vệ draft. |
| HTTP 409 revision conflict. | CONFLICT, yêu cầu merge/giải quyết theo domain. |
| HTTP 409 operation đang xử lý. | Giữ key, backoff hoặc status lookup theo API. |
| HTTP 422 validation/key payload mismatch. | Không retry mù; map field errors hoặc điều tra lỗi idempotency. |
| HTTP 429/503. | Backoff/jitter, tôn trọng `Retry-After` khi API công bố. |
| HTTP 500 sau server side effect. | Không chắc chưa commit; theo contract chuyển UNKNOWN/reconcile. |

Status code chỉ là **đầu vào**, không tự đủ để đưa ra domain state. Ví dụ `409` có thể là conflict revision, operation in progress hoặc business rule; cần dựa vào **endpoint và error code/schema**.

### 12.4. Cancel local không đồng nghĩa rollback server

Khi user chọn “Dừng chờ”, app có thể hủy `Job`/`Task` và không tiếp tục chờ response trong UI; **không chứng minh server chưa commit**. Nếu operation đã in-flight, nên giữ operation ID để đối chiếu. Để **hủy nghiệp vụ thật**, backend cần command/cancel API và xác nhận trạng thái có hiệu lực; với giao dịch đã commit, có thể cần compensating action.

## 13. Chọn cách xử lý xung đột dựa trên dữ liệu, không dựa vào khẩu hiệu

Hai kỹ thuật viên có thể sửa cùng JOB-101 trên hai thiết bị. Nếu app luôn chọn “bản sửa cuối cùng thắng” mà không kiểm tra revision, có thể xóa mất số đo hoặc ảnh quan trọng. Cần phân loại **kiểu dữ liệu và mức độ chấp nhận mất thông tin**.

### 13.1. Ví dụ conflict theo revision

~~~text
Thiết bị A tải JOB-101, serverRevision=7.
A offline, sửa trường "áp suất" = 5.3.

Thiết bị B online, sửa trường "ghi chú an toàn",
server cập nhật revision=8.

A sync bản sửa dựa trên revision=7.
Server trả revision conflict / precondition failed.
~~~

Nếu hai trường khác nhau và domain cho phép, repository có thể merge theo **field-level policy**, nhưng phải xét validation và audit. Nếu cả hai sửa cùng trường đo, cần người dùng lựa chọn hoặc một quy tắc domain minh bạch. **Không dùng timestamp client làm thẩm quyền duy nhất** vì đồng hồ có thể lệch và thao tác “muộn nhất” không nhất thiết đúng.

### 13.2. Bảng chính sách gợi ý

| Kiểu dữ liệu | Cách cân nhắc | Rủi ro nếu dùng last-write-wins mù quáng |
|---|---|---|
| Trạng thái “đã đọc” cá nhân. | Idempotent mark/OR semantics theo domain. | Thấp nếu action có thể lặp. |
| Danh sách ghi chú append-only. | Stable item ID, merge theo item, không append trùng. | Trùng record nếu retry không có idempotency. |
| Checklist nhiều trường độc lập. | Field-level merge nếu không vi phạm business rule. | Một trường có thể ghi đè bằng bản cũ. |
| Số đo kỹ thuật cùng trường. | Conflict explicit/human review theo domain. | Mất số đo có ý nghĩa an toàn. |
| Ảnh bằng chứng. | Lưu thành file/item riêng, stable attachment ID. | Mất/bị thay bằng ảnh khác khi ghi đè một blob. |
| Phê duyệt cuối và chữ ký. | Server-only transaction, version/role validation. | Hành vi trái quyền hoặc lịch sử audit không đúng. |

CRDT, event sourcing hoặc delta sync **có thể hữu ích** cho một số domain, nhưng không tự biến mọi thay đổi thành merge an toàn. Chúng tăng chi phí thiết kế, lưu trữ và test; chỉ chọn khi **ngữ nghĩa dữ liệu thực sự cho phép** và số lượng conflict biện minh được độ phức tạp.

### 13.3. Conflict là một trạng thái người dùng cần hiểu

Ví dụ giao diện:

~~~text
JOB-101 có bản mới trên máy chủ.
Số đo bạn nhập khi ngoại tuyến vẫn được giữ trên thiết bị.
Hãy xem hai phiên bản trước khi nộp.

[Xem thay đổi] [Giữ làm bản nháp]
~~~

UI không tự xóa draft khi server từ chối. Nếu phải đưa user về một màn hình giải quyết, cần giữ **base revision, local changes và server version** đủ để so sánh, nhưng không đưa credentials/PII vào crash log.

### 13.4. Các chức năng xóa cần suy nghĩ riêng

“Xóa” có thể là một **tombstone local** chờ server hoặc một thao tác không thể hoàn tác. Nếu đồng bộ chưa xong, item có thể biến khỏi UI nhưng vẫn còn trên server. UX nên phân biệt **ẩn khỏi thiết bị**, **đã yêu cầu xóa** và **đã xóa phía server**. Với dữ liệu chịu retention/audit, việc xóa phải tuân theo backend policy; không tự hứa xóa vĩnh viễn khi offline.

## 14. Android: hiện thực phần được lựa chọn với Room và WorkManager

### 14.1. Phân chia trách nhiệm

Android có nhiều công cụ cho offline-first, nhưng **không phải cứ thêm thư viện là có tính năng**:

| Thành phần | Dùng vào việc gì? | Không giải quyết tự động |
|---|---|---|
| **Room** | Persist dữ liệu cấu trúc, transaction, quan sát truy vấn qua Flow, migration schema. | Quyền server, conflict merge, idempotency HTTP. |
| **DataStore** | Preferences/cấu hình nhỏ, trạng thái không phải DB quan hệ. | Thay database/outbox nhiều bản ghi và transaction phức tạp. |
| **File storage** | Ảnh, attachment, file draft có dung lượng lớn. | Bảo vệ ownership/cleanup/dedup hoặc upload server. |
| **WorkManager** | Điều phối deferred work bền vững với constraints và retry policy. | Chạy **ngay lập tức**, đúng giờ tuyệt đối hoặc đúng một HTTP request. |
| **ConnectivityManager** | Tín hiệu mạng và mạng bị thay đổi. | Chứng minh API truy cập được, server đã commit hoặc session còn hạn. |
| **ViewModel + StateFlow** | Quan sát dữ liệu domain và trình bày state theo lifecycle. | Lưu outbox qua process death nếu chỉ nằm trong RAM. |

### 14.2. Mẫu Room cho draft và outbox

~~~kotlin
import androidx.room.Dao
import androidx.room.Database
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.RoomDatabase
import androidx.room.withTransaction
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "field_drafts")
data class DraftEntity(
    @PrimaryKey val localId: String,
    val accountId: String,
    val jobId: String,
    val baseRevision: Long,
    val formJson: String,
    val syncStatus: String,
    val updatedAtMillis: Long
)

@Entity(tableName = "field_outbox")
data class OutboxEntity(
    @PrimaryKey val operationId: String,
    val accountId: String,
    val localDraftId: String,
    val frozenRequestJson: String,
    val payloadRevision: Long,
    val status: String,
    val attemptCount: Int
)

@Dao
interface DraftDao {
    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun putDraft(draft: DraftEntity)

    @Query(
        "SELECT * FROM field_drafts " +
            "WHERE accountId = :accountId " +
            "ORDER BY updatedAtMillis DESC"
    )
    fun observeDrafts(accountId: String): Flow<List<DraftEntity>>
}

@Dao
interface OutboxDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insertOperation(operation: OutboxEntity)

    @Query(
        "SELECT * FROM field_outbox " +
            "WHERE accountId = :accountId " +
            "AND status IN ('QUEUED', 'RETRYABLE', 'UNKNOWN')"
    )
    suspend fun pendingForAccount(
        accountId: String
    ): List<OutboxEntity>
}

@Database(
    entities = [DraftEntity::class, OutboxEntity::class],
    version = 1
)
abstract class FieldDatabase : RoomDatabase() {
    abstract fun drafts(): DraftDao
    abstract fun outbox(): OutboxDao
}
~~~

Đây là **schema giảng dạy**, không phải schema migration/retry hoàn chỉnh. Trong sản phẩm thực:

- Có thể dùng enum với converter thay chuỗi trạng thái, có index theo owner/status/time và tránh query toàn bộ outbox.
- Cần `lease/claim` để nhiều worker không cùng gửi một operation trong process/thiết bị; **idempotency trên server vẫn bắt buộc**.
- Cần kiểm tra owner, transaction khi update status/IDs, retry schedule, phiên bản DB và xử lý corrupt/partial data.
- `formJson` chứa dữ liệu người dùng; không đưa vào log. Với thông tin nhạy cảm, bảo vệ storage theo threat model.

### 14.3. Ghi draft và outbox cùng một transaction

~~~kotlin
import java.util.UUID

class DraftLocalWriter(
    private val database: FieldDatabase
) {
    suspend fun saveAndQueue(
        accountId: String,
        draft: DraftEntity,
        frozenRequestJson: String
    ): String {
        require(draft.accountId == accountId)
        val operationId = UUID.randomUUID().toString()
        database.withTransaction {
            database.drafts().putDraft(
                draft.copy(syncStatus = "QUEUED")
            )
            database.outbox().insertOperation(
                OutboxEntity(
                    operationId = operationId,
                    accountId = accountId,
                    localDraftId = draft.localId,
                    frozenRequestJson = frozenRequestJson,
                    payloadRevision = draft.baseRevision,
                    status = "QUEUED",
                    attemptCount = 0
                )
            )
        }
        return operationId
    }
}
~~~

**Giải thích:** nếu một trong hai bước ném lỗi, `withTransaction` rollback các thao tác DB trong transaction. Sau khi hàm trả về thành công, UI có cơ sở nói **“Đã lưu/yêu cầu gửi trên thiết bị”**. **Chưa thể nói “server đã nhận”.**

**Cảnh báo:** ví dụ tạo operation ID mới **cho một ý định gửi mới**. Nếu hàm bị gọi lại do retry UI hoặc process restart cho **cùng ý định đã enqueue**, không được sinh UUID mới: repository cần tra cứu pending operation theo owner/intent và tái sử dụng ID cũ. Nếu draft được chỉnh sửa trong lúc operation in-flight, cần policy về payload frozen ở mục 11.

### 14.4. State holder không giữ source of truth trong Composable

~~~kotlin
data class DraftRow(
    val localId: String,
    val jobId: String,
    val syncLabel: String
)

class DraftRepository(
    private val dao: DraftDao
) {
    fun observeDraftRows(
        accountId: String
    ): Flow<List<DraftRow>> =
        dao.observeDrafts(accountId).map { drafts ->
            drafts.map { draft ->
                DraftRow(
                    localId = draft.localId,
                    jobId = draft.jobId,
                    syncLabel = when (draft.syncStatus) {
                        "SYNCED" -> "Đã đồng bộ"
                        "QUEUED" -> "Chờ đồng bộ"
                        "CONFLICT" -> "Cần xử lý xung đột"
                        "UNKNOWN" -> "Chưa rõ kết quả gửi"
                        else -> "Đã lưu trên thiết bị"
                    }
                )
            }
        }
}
~~~

Đoạn mã minh họa cần import `kotlinx.coroutines.flow.map`, các dependencies Room/Flow phù hợp. UI Compose dùng `collectAsStateWithLifecycle()` khi có Android Lifecycle và giữ actions như `onSaveDraft`/`onRetrySync` ở ViewModel/use case. **Không gọi network trong thân Composable** hoặc dùng `remember { mutableStateOf(list) }` như cơ chế duy nhất giữ draft.

### 14.5. WorkManager điều phối, không quyết định tính đúng đắn

Pseudocode cho Worker:

~~~kotlin
class FieldSyncWorker(
    context: Context,
    params: WorkerParameters,
    private val syncCoordinator: SyncCoordinator
) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        return try {
            syncCoordinator.drainPendingForActiveOwner()
            Result.success()
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (temporary: RetryableSyncException) {
            Result.retry()
        } catch (fatal: PermanentSyncException) {
            // Từng operation phải được ghi trạng thái lỗi đúng DB.
            Result.failure()
        }
    }
}
~~~

`SyncCoordinator` và exception types là **API minh họa do dự án định nghĩa**, không phải class Android có sẵn. Mẫu constructor với dependency bổ sung cần `WorkerFactory`/DI integration khi dùng thật. Không cho Worker nhận **account hiện tại bất kỳ** rồi gửi tất cả outbox; từng command phải được kiểm tra **accountId, session scope và credential tương ứng**.

WorkManager xử lý deferred work với **constraints** như network connected và backoff; Android/OS có quyền trì hoãn. Nếu worker đã chạy xong đúng lúc một outbox item mới được insert, phải có chiến lược **enqueue/drain lại**; đặt một `UniqueWork` với policy `KEEP` **không tự bảo đảm** mọi item mới sẽ luôn được xử lý. Sau process death cần recovery claim/in-flight state, không dựa vào `Job` còn sống.

### 14.6. Tải ảnh: quyền và dung lượng là một phần phạm vi

Chụp ảnh có thể thực hiện offline nhưng cần:

1. Xin camera/storage access đúng nền tảng, chỉ khi người dùng cần.
2. Ghi file vào **vị trí bền vững phù hợp**; không để metadata draft tham chiếu file cache dễ bị hệ điều hành xóa.
3. Lưu checksum/size/type/owner metadata; không lấy raw path không an toàn từ server.
4. Tạo thao tác upload có ID và resume/dedup theo API contract.
5. Sau server ACK, có chính sách xóa/giữ file local theo retention; **không xóa file đang là bản sao duy nhất khi chưa sync**.

## 15. iOS/iPadOS: local store, Swift concurrency và tác vụ nền

### 15.1. Công cụ và giới hạn

| Thành phần | Vai trò | Điều không được giả định |
|---|---|---|
| **Core Data / SQLite / SwiftData** | Persist draft/metadata, query/observation và transaction theo framework. | Tự đồng bộ với backend tùy ý chỉ vì model được lưu. |
| **FileManager / app container** | Lưu file ảnh/attachment trong thư mục phù hợp. | File ở thư mục temporary/cache sẽ tồn tại mãi. |
| **URLSession** | HTTP request và upload/download. | Kết quả client cancel nghĩa là server rollback. |
| **Background URLSession** | Các transfer đáp ứng yêu cầu background theo OS. | Mọi HTTP JSON request sẽ chạy ngay sau khi app bị kill. |
| **BGTaskScheduler** | Đề nghị OS dành thời gian làm việc nền khi đủ điều kiện. | Lịch chạy chính xác hoặc periodic sync 100% theo phút định sẵn. |
| **NWPathMonitor** | Quan sát trạng thái đường truyền mạng. | Xác minh backend reachable/operation committed. |
| **SwiftUI Observation/state holder** | Hiển thị nội dung local và sync status. | Tự bền vững qua app termination nếu state chỉ ở RAM. |

### 15.2. Domain contract tách local save khỏi server ACK

~~~swift
import Foundation

enum DraftSyncState: String, Codable, Sendable {
    case localOnly
    case queued
    case sending
    case synced
    case unknown
    case conflict
    case rejected
}

struct FieldDraft: Identifiable, Codable, Sendable {
    let id: UUID
    let accountId: String
    let jobId: String
    let baseRevision: Int
    var formData: Data
    var syncState: DraftSyncState
}

struct QueueReceipt: Sendable {
    let localDraftId: UUID
    let operationId: UUID
    let state: DraftSyncState
}

protocol OfflineDraftStore: Sendable {
    func persistDraftAndOutboxAtomically(
        draft: FieldDraft,
        operationId: UUID,
        frozenPayload: Data
    ) async throws

    func listDrafts(for accountId: String) async throws
        -> [FieldDraft]
}

actor DraftCoordinator {
    private let store: any OfflineDraftStore

    init(store: any OfflineDraftStore) {
        self.store = store
    }

    func saveAndQueue(
        _ draft: FieldDraft,
        frozenPayload: Data
    ) async throws -> QueueReceipt {
        let id = UUID()
        try await store.persistDraftAndOutboxAtomically(
            draft: draft,
            operationId: id,
            frozenPayload: frozenPayload
        )
        return QueueReceipt(
            localDraftId: draft.id,
            operationId: id,
            state: .queued
        )
    }
}
~~~

Mẫu đặt **transaction guarantee ở `OfflineDraftStore` implementation**, không phải ở Swift actor. `actor` chỉ bảo vệ state theo isolation của nó; **một `await` có thể cho task khác xen vào**, và bản ghi DB/file cần transaction thực. `UUID()` ở đây được sinh cho **ý định mới**; retry một operation đã enqueue phải tìm lại operation ID, không gọi `saveAndQueue` để tạo ý định khác.

Production cần biến `formData` thành schema typed/validation phù hợp, ràng buộc `accountId` với session, bảo vệ file, metadata outbox, migration và error mapping. Với Swift 6 strict concurrency, implementation `OfflineDraftStore` có thể là actor hoặc actor-isolated adapter để tránh race với managed object context; không truyền `NSManagedObject` không-Sendable qua actor tùy tiện.

### 15.3. SwiftUI quan sát state, không tự upload trong `body`

~~~swift
enum OfflineScreenState {
    case checkingCache
    case available([FieldDraft], refreshing: Bool)
    case missingLocalData
    case error(String)
}

// Pseudocode giao diện:
// switch screenState {
//   case .checkingCache: ProgressView("Đang tải bản lưu")
//   case .available(let drafts, _): List(drafts) { ... }
//   case .missingLocalData: Text("Chưa tải phiếu để dùng offline")
//   case .error(let message): retry UI
// }
//
// User action -> ViewModel/coordinator -> repository/local store.
// Server acknowledgement -> repository update -> UI state.
~~~

Không gọi `URLSession.data(for:)` trực tiếp trong SwiftUI `body`. `.task(id:)` có thể phù hợp để **bắt đầu đọc/refresh theo lifecycle**, nhưng không nên đặt thao tác tạo bản ghi có side effect trong một lifecycle callback dễ được kích hoạt lại nếu chưa có command identity/idempotency.

### 15.4. Công việc nền và tính bền vững

- **BGTaskScheduler** cho phép hệ điều hành lên lịch công việc thích hợp theo điều kiện thiết bị; không có cam kết chạy đúng thời điểm user muốn.
- **Background URLSession** hữu ích cho file transfer được API hỗ trợ, với delegate/session identifier/lifecycle đúng. Đừng dùng nó như lời hứa “app bị kill mà mọi JSON command chắc chắn hoàn tất”.
- Lưu **pending operation và file reference trước**, rồi yêu cầu scheduling; nếu hệ điều hành không cấp thời gian, app cần **resume khi được mở lại**.
- Khi đăng xuất/đổi tài khoản, sync coordinator phải dừng/suspend work đúng owner; background callback cũ không được gán dữ liệu U-17 vào giao diện U-28.
- Khi upload ảnh, bảo đảm file vẫn tồn tại và có quyền đọc cho tới khi transfer hoàn thành; tránh file ở temporary bị dọn trong lúc request vẫn chờ.

### 15.5. Quyết định giữa Core Data, SwiftData và SQLite

Chọn theo deployment target, mức độ mature của dự án, migration strategy và khả năng test. **Core Data/SwiftData không tự giải quyết conflict nghiệp vụ giữa server và offline edits**; phải xây repository/sync policy. Nếu dùng cả Android và iOS chung API, có thể **chia sẻ domain contract/logic bằng KMP** khi lợi ích cao hơn chi phí tích hợp, nhưng lifecycle, keychain, background scheduling và permissions vẫn cần adapter từng nền tảng.

## 16. Kết nối là tín hiệu để lập lịch, không phải kết quả nghiệp vụ

### 16.1. Phân biệt “đường mạng” và “dịch vụ sẵn sàng”

Trên Android, `ConnectivityManager`/`NetworkCapabilities` có thể cho biết thiết bị có một network đang hoạt động và một số thuộc tính như internet capability, validated network, metered status. Trên iOS, `NWPathMonitor` báo path như `satisfied`/`unsatisfied` cùng các thuộc tính liên quan. Đây là **thông tin hỗ trợ UX và scheduling**.

**Không được suy ra:** path satisfied hoặc internet capability = API authenticated = request đã commit. Captive portal, DNS fail, TLS certificate fail, reverse proxy lỗi và token expired đều có thể xảy ra khi path được báo là sẵn sàng.

### 16.2. Chiến lược bắt đầu sync

1. Khi người dùng bấm “Đồng bộ” trong app và có credential phù hợp, thử thực hiện theo budget rõ ràng.
2. Khi local transaction tạo outbox pending, **đề nghị scheduler** kiểm tra điều kiện mạng.
3. Khi app trở lại foreground, query local outbox, khôi phục lease/in-flight và thử reconcile theo policy.
4. Khi OS cấp background execution, drain queue trong thời gian được cấp; nếu bị dừng, **không mất bản ghi**.
5. Khi HTTP trả 429/503, dùng backoff/jitter và `Retry-After` nếu server hỗ trợ; tránh vòng lặp tức thời chỉ vì network monitor phát connected.
6. Nếu đang đăng xuất hoặc phiên không đủ quyền, **pause đúng account** thay vì gửi bằng bất kỳ token nào còn tồn tại.

### 16.3. Hạn chế dữ liệu di động và năng lượng

Một phiếu có 100 MB ảnh không nhất thiết nên upload ngay khi máy chuyển sang mạng di động đắt tiền. Có thể:

- Sync metadata/text nhỏ khi có mạng hợp lệ.
- Cho user chọn **chỉ tải ảnh qua Wi-Fi** hoặc xác nhận dùng dữ liệu di động nếu UX cho phép.
- Giới hạn số upload đồng thời và kích thước batch.
- Cho user thấy kích thước còn chờ gửi, số phiếu chưa tải đủ.
- Ưu tiên công việc có deadline hoặc nội dung do người dùng vừa nhập thay vì download nhiều tài liệu có độ ưu tiên thấp.

Các tùy chọn này nên là **policy rõ theo sản phẩm và cài đặt**, không biến thành một heuristic không giải thích được. Cần xử lý trường hợp người dùng chỉ có mạng di động trong nhiều ngày; nếu bật Wi-Fi-only, app phải báo vì sao hàng đợi chưa chạy.

## 17. UX offline-first: hiển thị một sự thật chính xác ở mỗi giai đoạn

### 17.1. Bộ trạng thái hiển thị gợi ý

| Domain state | Thông điệp có thể hiển thị | Hành động hợp lệ |
|---|---|---|
| Chưa có dữ liệu local. | “Chưa tải phiếu này để dùng ngoại tuyến.” | Kết nối để tải, quay lại danh sách đã tải. |
| Có cache, không xác minh được độ mới. | “Đang xem bản đã tải ngày …” | Tiếp tục đọc theo policy; làm mới khi có mạng. |
| Đã lưu draft local. | “Đã lưu trên thiết bị.” | Tiếp tục sửa, xem bản nháp. |
| Outbox QUEUED. | “Chờ kết nối để gửi.” | Xem chi tiết, hủy ý định chưa gửi nếu policy cho phép. |
| SENDING. | “Đang gửi; chưa có xác nhận từ máy chủ.” | Đợi hoặc dừng chờ theo policy. |
| UNKNOWN. | “Chưa xác định máy chủ đã nhận hay chưa.” | Kiểm tra trạng thái/thử lại cùng yêu cầu. |
| SYNCED. | “Đã đồng bộ với máy chủ lúc …” | Xem bản server, tiếp tục công việc. |
| CONFLICT. | “Có bản mới; cần xem lại thay đổi.” | Xem hai phiên bản, giải quyết. |
| PERMISSION_REJECTED. | “Không còn quyền gửi thay đổi này.” | Giữ/khóa draft phù hợp, đăng nhập lại hoặc liên hệ quản trị. |
| SERVER_PROCESSING. | “Máy chủ đã nhận, đang xử lý.” | Theo dõi kết quả; chưa nói hoàn tất. |

Không dùng nhãn “Đã lưu” mơ hồ nếu người dùng không biết lưu **ở thiết bị** hay **máy chủ**. Trong các nghiệp vụ quan trọng, dòng trạng thái nên nói rõ cả nơi lưu lẫn bước tiếp theo.

### 17.2. Mẫu giao diện cho JOB-101

~~~text
JOB-101 · Kiểm tra máy bơm

Đang xem bản tải về (phiên bản 7)
Cập nhật lần cuối trên thiết bị: 14/12/2026, 16:20

Áp suất: [5.3]
Ghi chú: [Đã kiểm tra bộ lọc]
Ảnh: 2 ảnh đã lưu trên thiết bị

[Lưu bản nháp]   [Xếp hàng gửi]

Trạng thái hiện tại:
  Đã lưu trên thiết bị · Chưa đồng bộ với máy chủ

Hành động “Phê duyệt cuối”:
  Cần kết nối và quyền quản lý phù hợp.
~~~

Đây là **bố cục minh họa** chứ không phải UX cố định. Nút “Xếp hàng gửi” phải bị vô hiệu hoặc giải thích khi local validation chưa đạt; nút “Phê duyệt cuối” không được biến thành “đã duyệt” khi device offline.

### 17.3. Accessibility và sự rõ ràng

- Không chỉ dùng biểu tượng đám mây gạch chéo hay màu cam để nói “Chờ đồng bộ”. Có text giúp TalkBack/VoiceOver.
- Lỗi đồng bộ phải có **hành động cụ thể**: xem lỗi, thử lại, xem conflict, liên hệ hỗ trợ; không chỉ “Đã có lỗi”.
- Nếu icon trạng thái thay đổi trong danh sách, giữ stable item ID để không mất vị trí focus/scroll bất ngờ.
- Khi đang upload 20 ảnh, hiển thị tiến trình dựa vào dữ liệu thật nếu có, không dựa trên một spinner vĩnh viễn.
- Cho phép người dùng đóng màn hình mà **draft đã lưu không mất**, kể cả khi network request đang chạy.
- Khi local save thất bại vì hết dung lượng, **không báo lưu thành công**; cần giữ input trong UI để user có cơ hội khắc phục, đồng thời cảnh báo rủi ro khi rời màn hình.

### 17.4. “Thử lại” phải có ngữ nghĩa

Nếu đã có một operation gửi dở OP-501, nút “Thử lại” cần **retry OP-501** theo backend contract, không sinh OP-502 như một ý định mới. Nếu user muốn tạo bản ghi khác, đó là **một command khác** có ID mới. Đừng dùng debounce nút như biện pháp duy nhất chống duplicate; **retry an toàn cần server idempotency**.

### 17.5. Không che dữ liệu chỉ vì refresh thất bại

Một app offline-first nên phân biệt **lỗi làm mới** với **không có dữ liệu**:

~~~text
Cache có 8 phiếu; refresh server trả 503:
  Hiển thị 8 phiếu đã tải, kèm “Chưa làm mới được”.

Cache chưa có phiếu nào; không có mạng:
  Hiển thị “Chưa tải dữ liệu để dùng offline”,
  KHÔNG khẳng định “Không có công việc”.

Server xác nhận không có phiếu và cache đã được reconcile:
  Có thể hiển thị “Chưa có phiếu được giao”.
~~~

## 18. Bảo mật, quyền truy cập và nhiều tài khoản khi offline

### 18.1. Offline access là một policy, không phải cách vượt 401/403

Một user có thể xem dữ liệu local đã tải trong một **khả năng offline được cấp trước**; nhưng khi server trả 403 hoặc quyền đã bị revoke, app không thể tự tái cấp quyền chỉ vì bản cache vẫn còn. Với dữ liệu có rủi ro cao, có thể yêu cầu:

- Chỉ sử dụng cache sau **local device unlock** và trong một khoảng tối đa được policy cho phép.
- Không lưu một số trường nhạy cảm offline.
- Xóa/khóa partition theo account sau logout, mất thiết bị hoặc khi chính sách thu hồi được đồng bộ.
- Đánh dấu **chưa xác minh quyền mới** khi offline.
- Không cho hành động ghi/duyệt server-side nếu không có online auth/authorization.

**Đăng nhập bằng sinh trắc học trên thiết bị không tự chứng minh quyền server hiện hành.** Face ID/Touch ID/BiometricPrompt chỉ có thể là một phần điều kiện mở dữ liệu local theo policy.

### 18.2. Account isolation bắt buộc

Giả sử U-17 đang offline và có một outbox OP-501. U-17 logout rồi U-28 login:

1. UI thuộc U-28 không được render draft/cache của U-17.
2. Worker không được lấy access token của U-28 để gửi OP-501 của U-17.
3. Operation OP-501 phải **giữ owner U-17**, được suspend/khóa hoặc xử lý theo chính sách logout.
4. Một callback server U-17 đến muộn phải không ghi UI U-28; repository cần kiểm tra account/session generation trước khi cập nhật state, và dữ liệu U-17 chỉ vào đúng partition nếu policy còn cho phép.
5. Nếu logout có chính sách xóa local data, phải giải thích nguy cơ mất draft chưa sync, xác định transaction cleanup và remote revocation khác nhau.

Với backend đa tenant, **không chỉ lọc theo user ID ở UI**; repository/query DB/outbox phải phân vùng theo `accountId + tenantId` phù hợp, và backend kiểm tra ownership từng request.

### 18.3. Bảo vệ dữ liệu khi thiết bị bị mất

Local-first nghĩa là nhiều dữ liệu nằm trên thiết bị. Threat model có thể cần encryption at rest, file protection, keystore/keychain-backed key management, device lock, backup policy, remote wipe policy và data minimization.

**Room và Core Data không tự bảo đảm toàn bộ dữ liệu đã mã hóa theo mọi threat model.** Đối với iOS cần xem Data Protection/file attributes và Keychain; với Android xem Keystore-backed encryption và chính sách file/database storage. Đừng gắn chữ “encrypted” vào backlog khi chưa có threat model, key lifecycle, migration và test restore.

### 18.4. Quyền riêng tư, log và ảnh

- Không ghi access token, nội dung ghi chú riêng tư, ảnh, tọa độ chính xác hoặc payload outbox vào crash/analytics log.
- Log có thể dùng `operation_id_hash`/status/attempt/elapsed time theo chính sách, nhưng vẫn cần xét khả năng liên kết dữ liệu nhạy cảm.
- Ảnh có thể chứa thông tin vị trí/EXIF, người hoặc số seri thiết bị; trước khi upload/sharing cần policy xử lý metadata phù hợp.
- Cache có thể còn sau backup/restore hoặc chuyển thiết bị; phải xác định rõ khả năng phục hồi và owner binding.
- Khi user yêu cầu xóa dữ liệu, phân biệt **local deletion**, **remote deletion** và **thao tác chưa đồng bộ**. Không tuyên bố xóa phía server khi không có ACK.

## 19. Dung lượng, pin, dữ liệu mạng và độ bền dữ liệu

### 19.1. Ngân sách lưu trữ phải gắn với chức năng

Ví dụ, một người dùng có:

~~~text
10 phiếu đã giao × 0,2 MB metadata/checklist = 2 MB
Mỗi phiếu 4 ảnh × 3 MB = 12 MB/phiếu
10 phiếu × 12 MB ảnh = 120 MB
Tổng minh họa ≈ 122 MB, chưa gồm database index/thumbnails
~~~

Các con số chỉ là **giả định luyện tính toán**. Nếu user có 100 phiếu và ảnh độ phân giải cao, dung lượng có thể tăng rất nhanh. Vì vậy cần:

- **Quota** theo số bản ghi/file và tổng bytes, theo chính sách thiết bị/tài khoản.
- Download theo nhu cầu/ưu tiên, có thể giảm kích thước ảnh preview nhưng giữ bản gốc khi cần bằng chứng.
- Cleanup các bản tải có thể tái tạo và đã hết retention; **không xóa dữ liệu chưa sync** khi hết cache quota.
- Cảnh báo sớm khi bộ nhớ thấp, cho user xem nội dung đang chờ gửi.
- Xử lý upload file từng phần/resume nếu server hỗ trợ, tránh gửi lại file lớn từ đầu không cần thiết.
- Đo pin/network trong điều kiện Wi-Fi yếu, chuyển mạng và app nền — không chỉ trên giả lập mạng nhanh.

### 19.2. File và database không luôn commit chung

Ảnh local thường nằm trong filesystem, metadata và outbox ở database. Không có một transaction ACID bao trùm cả hai hệ thống theo mặc định. Một pattern:

1. Ghi ảnh tạm thành file hợp lệ, kiểm tra size/hash và đồng bộ file khi cần theo threat model.
2. Chuyển/đánh dấu file sang vị trí bền vững trong app container.
3. Trong DB transaction, lưu attachment metadata + draft/outbox reference.
4. Nếu transaction fail, đánh dấu file orphan để cleanup có kiểm soát; nếu file không còn, cập nhật trạng thái lỗi và không báo đã lưu đủ ảnh.

Hãy test **crash ở từng bước**, vì “đã lưu” phải có nghĩa app có thể đọc lại đầy đủ sau restart.

### 19.3. Backup và restore không tự khôi phục sync đúng

Nếu local DB/outbox được sao lưu sang thiết bị khác, operation IDs, auth/session và file paths có thể không còn phù hợp. Có thể cần exclude một số dữ liệu backup hoặc rebind account/session trước khi tiếp tục. **Không tự gửi toàn bộ outbox đã restore bằng credential của một account khác**. Những thiết bị có policy dữ liệu nhạy cảm có thể yêu cầu backup encryption hoặc tắt backup của tập dữ liệu cụ thể.

### 19.4. Tính năng offline cũng có chi phí vận hành server

Mỗi thiết bị có thể giữ hàng nghìn operation rồi gửi đồng loạt khi trở lại mạng. Backend cần rate limiting, batch/status APIs, idempotency registry, retention, monitoring conflict và quota. Thiết kế tốt cần **cả client lẫn server** tính đến reconnect storms, không chỉ app chờ có Wi-Fi rồi lập tức POST tất cả.

## 20. Kiểm thử và khả năng quan sát: chứng minh offline capability bằng sự kiện thật

### 20.1. Ma trận kiểm thử tối thiểu

| Ca | Cách tạo tình huống | Kết quả mong muốn |
|---|---|---|
| **Mất mạng trước khi mở app** | Airplane mode, app đã tải JOB-101. | Mở đúng phiếu local, ghi nhãn độ tươi. |
| **Mất mạng khi chưa có cache** | App mới cài, không tải dữ liệu. | Không báo “không có công việc”; chỉ ra chưa có dữ liệu ngoại tuyến. |
| **Lưu draft offline** | Nhập số đo khi không có mạng. | Local transaction thành công, reload vẫn còn data. |
| **Process death sau local commit** | Hệ điều hành/OS kill app rồi mở lại. | Draft và outbox còn; không tạo operation ID mới cho cùng intent. |
| **Hết dung lượng khi lưu ảnh** | Giới hạn disk space/test injection. | Báo lỗi local save, không hứa “đã lưu ảnh”. |
| **Network rớt giữa upload** | Cắt mạng sau upload chunk hoặc sau POST. | Resume/retry theo server contract, không duplicate. |
| **Server commit nhưng response mất** | Drop response sau khi server đã ghi operation. | UNKNOWN → status/retry cùng key, không tạo bản ghi thứ hai. |
| **Hai worker cùng claim** | Cho hai consumer chạy gần đồng thời. | Local claim/lease và backend idempotency chặn duplicate. |
| **Mạng trở lại, rate limit** | Server trả 429/Retry-After. | Có backoff/jitter, không request storm. |
| **Server revision mới** | Thiết bị B sửa JOB-101 trong lúc A offline. | Phát hiện conflict, không overwrite vô thức. |
| **401/403 khi sync** | Expired token hoặc quyền bị thu hồi. | Refresh/login hoặc permission state đúng, không gửi bằng account khác. |
| **Logout U-17 rồi login U-28** | OP-501 vẫn pending. | Không hiển thị/gửi dữ liệu U-17 dưới U-28. |
| **Ảnh bị xóa ngoài ý muốn** | Mất file nhưng metadata còn. | Có trạng thái lỗi và đường xử lý, không ACK upload. |
| **OS trì hoãn background** | Không cho worker chạy ngay; mở app sau. | Outbox còn, resume đúng owner. |
| **Dữ liệu đã tải quá hạn** | Cache TTL/revision không còn phù hợp. | UI chặn hành động cần dữ liệu mới, nói rõ lý do. |
| **Accessibility** | TalkBack/VoiceOver, font lớn, network chập chờn. | Hiểu rõ local save/pending/synced/conflict bằng chữ và action. |

### 20.2. Đừng test tất cả bằng cách bật/tắt Wi-Fi

Airplane mode không tạo được tình huống **server đã commit nhưng response bị mất**, hoặc **hai worker đồng thời claim**. Test đúng cần kết hợp fake repository/network, integration server, database, time-controlled scheduler và một số device tests. Dùng **barrier/controllable fake network** thay vì `sleep(1000)` để dựng race có thể lặp lại.

### 20.3. Chỉ số nên đo sau khi phát hành

| Metric | Giúp trả lời điều gì? | Không suy ra quá mức |
|---|---|---|
| % phiên làm việc sử dụng dữ liệu local. | Offline capability có thật sự được dùng? | Không có nghĩa dữ liệu luôn đúng. |
| Tỷ lệ local save thành công. | User có mất draft do storage failures? | Không thay server sync success. |
| Outbox pending count/age. | Operation bị kẹt bao lâu? | Pending không luôn là lỗi nếu thiết bị chủ ý offline. |
| Sync success/unknown/conflict/rejected rates. | Backend contract và mạng hoạt động ra sao? | Một HTTP request thất bại không chắc business operation thất bại. |
| Duplicate business records trên server. | Idempotency có bị lỗi? | Đếm số HTTP calls không đủ chứng minh duplicate. |
| Cache hit/staleness age. | UI nhanh và dữ liệu có đủ mới? | Cache hit cao có thể là dữ liệu quá cũ. |
| Disk usage theo loại file. | Quota/caching có phù hợp không? | Không lưu path/ảnh riêng tư vào analytics. |
| Time to usable content. | Người dùng mở phiếu được nhanh đến đâu? | Không bằng mỗi network latency khi cache hiển thị trước. |

**Định nghĩa metric/retention theo chính sách riêng tư**. Thông tin tài khoản, vị trí hiện trường và nội dung ảnh/draft không nên trở thành log mặc định. Một số điều tra có thể dùng operation ID dạng rút gọn/băm nếu phù hợp, nhưng vẫn phải kiểm soát khả năng liên kết.

## 21. Bài thực hành: quyết định chức năng offline cho một phiên kiểm tra hiện trường

### 21.1. Bối cảnh giả định

Nhóm sản phẩm triển khai bản phát hành đầu của ứng dụng **Sổ tay kiểm tra hiện trường** trên Android và iOS. Kỹ thuật viên **U-17** có hai phiếu được giao **JOB-101** và **JOB-202**; quản lý phê duyệt ở backend. Trong lúc làm việc, thiết bị có thể **mất kết nối trong 6 giờ**; trước khi rời văn phòng, user có thể tải dữ liệu bằng Wi-Fi.

**Các giả định học tập:**

| Thuộc tính | Giá trị |
|---|---|
| Tài khoản | U-17 là kỹ thuật viên; quyền quản lý/duyệt final thuộc vai trò khác. |
| Số phiếu hiện trường | JOB-101 và JOB-202; **2 phiếu**, đã được giao cho U-17 lúc tải. |
| Thời gian có thể offline | **6 giờ liên tục** ở hiện trường. |
| Dữ liệu phiếu | Mỗi phiếu có checklist version 3 và base revision 7 lúc tải. |
| Cần ghi | Trường số đo, ghi chú và tối đa **4 ảnh/phiếu**. |
| Ảnh giả định | **3 MB/ảnh**, chưa tính ảnh thumbnail hoặc overhead. |
| Kết nối để sync | Khi trở lại vùng có mạng; OS có thể trì hoãn background work. |
| Hành động duyệt cuối | Server phải xác thực role/revision và ghi nhận transaction. |
| Tài khoản thứ hai | U-28 có thể đăng nhập sau khi U-17 logout; không được nhìn/gửi draft U-17. |
| Mã operation minh họa | OP-501 là **một ý định gửi** của U-17, phải giữ ID khi retry. |

Các ID, revision, dung lượng và thời gian trên là **dữ kiện cố định trong bài tập**, không phải trạng thái hệ thống thật. Tình huống không yêu cầu một tool hay server đang chạy để trả lời phần phân tích, nhưng các test trong triển khai thực phải kiểm chứng được bằng fake/staging.

### 21.2. Danh sách tính năng được đề xuất

| Mã | Tính năng | Mong muốn người dùng |
|---|---|---|
| **F1** | Xem danh sách/chi tiết JOB-101, JOB-202 đã tải. | Biết phải làm gì không cần mạng. |
| **F2** | Tìm theo mã và từ khóa trong phiếu đã tải. | Không mất thời gian tìm. |
| **F3** | Điền số đo, checklist và lưu bản nháp. | Không mất công nhập khi app đóng. |
| **F4** | Chụp và gắn tối đa 4 ảnh/phiếu. | Có bằng chứng hiện trường. |
| **F5** | Đưa yêu cầu nộp biên bản vào hàng đợi. | Không phải nhớ gửi lại thủ công. |
| **F6** | Phê duyệt nghiệm thu cuối. | Công việc được quản lý xác nhận. |
| **F7** | Xem dashboard tình trạng tất cả nhóm theo thời gian thực. | Theo dõi tiến độ toàn doanh nghiệp. |
| **F8** | Đăng xuất và chuyển sang tài khoản U-28. | Không lộ nội dung của U-17. |

Đây là **tám hành động**, không phải tám màn hình. Ví dụ F4 “gắn ảnh” có thể lưu file local trước, còn **upload ảnh** là giai đoạn sync khác; F6 có thể cho soạn một yêu cầu duyệt, nhưng **kết quả duyệt** phải server xác nhận.

### 21.3. Chuỗi sự kiện

~~~text
t0  U-17 có Wi-Fi, tải JOB-101/JOB-202 và checklist v3, revision 7.
t1  Thiết bị mất mạng; U-17 mở JOB-101, nhập số đo và ghi chú.
t2  U-17 chụp 4 ảnh, lưu bản nháp, đóng hẳn ứng dụng.
t3  U-17 mở lại ứng dụng khi vẫn offline, muốn xem tất cả nội dung đã lưu.
t4  U-17 chọn “Nộp biên bản”; app có thể chỉ xếp hàng OP-501.
t5  Thiết bị có mạng trở lại. Backend nhận OP-501 và commit,
    nhưng response bị mất nên client không nhận ACK.
t6  Worker thử lại OP-501 sau khi reconnect.
t7  Thiết bị thứ hai đã cập nhật JOB-101 lên revision 8
    ở một trường nghiệp vụ; cần xét conflict với base revision 7.
t8  U-17 logout; U-28 login khi outbox khác của U-17 còn chờ.
~~~

**Không bắt buộc kết quả nào phải xảy ra theo thời gian thật**; đây là một thứ tự sự kiện giả định để phân tích. Khi thiết kế “nộp” ở t4, chỉ có thể cam kết **outbox đã lưu trên thiết bị**, chưa có server ACK. Ở t5 phải xét “timeout sau commit”, không tự kết luận nộp thất bại.

### 21.4. Nhiệm vụ thực hành

1. Từ F1–F8, phân loại từng chức năng thành **OFFLINE_REQUIRED / OFFLINE_LIMITED / ONLINE_REQUIRED / DEFER** và chỉ rõ lời hứa UX.
2. Với ít nhất F1, F3, F5 và F6, chạy qua các cửa **G0/G1/G2**; chỉ ra yếu tố nào phải do backend hỗ trợ.
3. Sử dụng công thức `P = 3V + 2O + 2F − 3R − 2C` để chấm **ít nhất năm chức năng**; giải thích vì sao điểm không vượt cửa an toàn.
4. Thiết kế sơ đồ luồng dữ liệu UI → ViewModel/state holder → repository → local DB/outbox → worker → backend cho F3/F5.
5. Liệt kê **dữ liệu phải tải tại t0** để F1–F4 có thể chạy thật sự khi offline; nêu khi nào người dùng biết một phiếu chưa “sẵn sàng ngoại tuyến”.
6. Tính tổng dung lượng giả định tối đa của ảnh cho **hai phiếu** khi mỗi phiếu gắn **4 ảnh, 3 MB/ảnh**; phân biệt ảnh với metadata/index overhead.
7. Tại t2–t3, cần bền vững hóa những gì để người dùng không mất bản nháp sau khi app bị loại khỏi RAM?
8. Tại t4, màn hình được phép hiển thị “Đã nộp thành công” chưa? Vì sao?
9. Tại t5–t6, dùng operation ID nào và cần backend contract gì để tránh tạo trùng?
10. Tại t7, nếu server revision là 8 còn draft dựa trên revision 7, cần làm gì trước khi overwrite?
11. Tại t8, logout U-17 và login U-28 phải xử lý cache/outbox/callback như thế nào?
12. Viết một ma trận **tối thiểu sáu test**, gồm airplane mode, process death, server commit mất ACK, conflict và account switching.
13. Chọn **P0** cho bản phát hành đầu trong trường hợp backend hiện **chưa** có API idempotency/revision; giải thích tại sao không nên hứa F5 hoàn chỉnh ngay.
14. Thiết kế nhãn trạng thái và hành động accessible cho các trạng thái **LocalSaved, Queued, Unknown, Synced, Conflict**.
15. Nêu **hai metric** để kiểm tra offline capability có tạo giá trị, và **hai metric** giúp phát hiện sync/data loss.

### 21.5. Dạng sản phẩm cần nộp

Một phương án phân tích tốt có:

- Bảng **F1–F8** nêu quyết định, điều kiện quyền/freshness và lời hứa UI.
- Bảng điểm có **các giả định minh bạch**; không áp điểm cho tác vụ chưa qua cửa.
- Sơ đồ local save → outbox → server ACK, trong đó có nhánh **Unknown** và **Conflict**.
- Một đoạn thiết kế data inventory, account partition và quá trình khôi phục sau process death.
- Ma trận test và **tiêu chí nghiệm thu có thể quan sát**.

Không yêu cầu người học tạo dữ liệu thật trên một hệ thống production. Có thể dùng giả lập/fake server và test account trong môi trường cô lập khi làm dự án thực hành triển khai.

## 22. Hướng giải tham khảo cho bài thực hành

### 22.1. Phân loại F1–F8

| Mã | Quyết định gợi ý | Cam kết khi mất mạng | Lý do/gate |
|---|---|---|---|
| **F1** | **OFFLINE_REQUIRED** | Hiện JOB-101/JOB-202 đã tải, ghi rõ version/time. | Giá trị cao, local read không yêu cầu ACK mới nếu policy cho phép. |
| **F2** | **OFFLINE_REQUIRED/P1** | Tìm **trong dữ liệu đã tải**, không phải toàn server. | Feasible từ local index; cần nói rõ phạm vi. |
| **F3** | **OFFLINE_REQUIRED** | Ghi draft vào DB, mở lại sau restart. | Bảo vệ công người dùng; chưa tự báo synced. |
| **F4** | **OFFLINE_REQUIRED nếu ảnh bắt buộc**, còn không P1 | Lưu ảnh trong app storage với metadata/owner. | Cần quota, file lifecycle và permission; chưa đồng nghĩa upload. |
| **F5** | **OFFLINE_LIMITED/P1 khi backend sẵn sàng** | Lưu **yêu cầu nộp chờ đồng bộ**. | Backend phải có idempotency/reconciliation, error contract và revision. |
| **F6** | **ONLINE_REQUIRED** | Có thể chuẩn bị dữ liệu, không phê duyệt final. | Server role/revision/transaction là authority. |
| **F7** | **ONLINE_REQUIRED hoặc cache chỉ để xem** | Dữ liệu cũ phải có nhãn. | Real-time và quyền thay đổi; không đưa số liệu cũ như đang live. |
| **F8** | **OFFLINE_REQUIRED cho local signout** | Khóa/xóa local access đúng policy ngay. | Remote revoke chưa chắc hoàn tất khi offline. |

**Đây là hướng giải**, không phải một sự thật duy nhất cho mọi app. Nếu khách hàng có quy định rằng phiếu JOB-101 không được xem sau khi mất kết nối quá 30 phút, F1 cần thêm TTL/capability checks và có thể chỉ là OFFLINE_LIMITED. Nếu ảnh bắt buộc cho mọi bước kiểm tra, F4 phải vào P0 dù chi phí cao.

### 22.2. Điểm và điều kiện an toàn

Dùng điểm ví dụ mục 6: F1=28, F2=21, F3≈21, F4≈12, F5≈9. Nếu không có backend idempotency/revision, **F5 không vượt G0/G2** dù được 9 điểm; chỉ nên triển khai local save và một nút **“Gửi khi có kết nối”** mà không hứa retry an toàn tự động trong release đầu.

F6 có thể rất có giá trị về nghiệp vụ nhưng không được “chấm cao rồi đưa vào offline”. Nó cần server authority, nên **ONLINE_REQUIRED**. F7 có thể hiển thị bản snapshot, nhưng phải ghi rõ **không phải dữ liệu thời gian thực**.

### 22.3. Dữ liệu chuẩn bị tại t0

Để F1–F4 hoạt động, cần tải tối thiểu:

~~~text
Account-scoped metadata:
  U-17 -> {JOB-101, JOB-202}

For each JOB:
  stable server ID
  base revision = 7
  assigned role/scope metadata theo policy
  chi tiết cần đọc
  checklist schema version = 3
  validation rules có thể chạy local
  file/tài liệu bắt buộc để xem khi offline

Locally generated:
  local draft ID
  draft content + updatedAt
  local image files + safe references
  sync state/outbox theo owner U-17 nếu có
~~~

Nếu thiếu checklist của JOB-202, UI phải chỉ rõ **JOB-202 chưa sẵn sàng hoàn toàn offline**. Nếu schema đã đổi và phiên bản cũ không còn được phép dùng, cần policy từ sản phẩm/server thay vì cố render form sai.

### 22.4. Tính dung lượng ảnh

\[
2\ \text{phiếu} \times 4\ \text{ảnh/phiếu} \times 3\ \text{MB/ảnh}
=24\ \text{MB}.
\]

Đây là **tổng dung lượng ảnh giả định**, **chưa gồm** database, JSON form, thumbnail, index, encryption overhead hoặc file tạm trong lúc chụp/upload. Nếu app cần giữ đồng thời ảnh gốc và bản nén, ngân sách có thể cao hơn 24 MB; không suy ra kích thước cuối bằng phép nhân này khi ảnh thật có độ phân giải và tỷ lệ nén khác nhau.

### 22.5. Trạng thái tại t2–t4

Ở t2, cần ghi draft, trạng thái local, attachment references và metadata trong một quy trình bền vững. File phải ở vị trí không bị xóa như temporary cache không bảo đảm; local commit thành công mới báo **“Đã lưu trên thiết bị”**.

Tại t3, sau khi app bị tạo lại, repository đọc local DB/file, khôi phục draft và trạng thái pending. **Không sinh operation ID mới** chỉ vì UI khởi động lại.

Tại t4, có thể enqueue **OP-501** nếu backend contract/cấu trúc client đã sẵn sàng. UI đúng là **“Yêu cầu nộp đã được lưu để gửi khi có mạng”**, không phải “Đã nộp thành công”.

### 22.6. Khi response mất tại t5–t6

Giả sử server đã commit OP-501 nhưng client timeout. Retry cùng operation key **OP-501**, với **frozen payload** ban đầu, hoặc tra cứu theo operation ID nếu API hỗ trợ. Backend cần atomic idempotency registry/unique constraint, payload fingerprint, phạm vi owner và TTL rõ. Không đổi thành OP-502 vì chỉ muốn thử lại.

Nếu TTL registry đã hết mà server không hỗ trợ tra cứu/business uniqueness, **không thể cam kết retry không tạo trùng**. Cần reconciliation theo business key hoặc manual review. `WorkManager`/`BGTaskScheduler` không thay backend guarantee.

### 22.7. Conflict ở t7

Draft của A dựa vào revision 7 nhưng server đã là revision 8. Backend trả conflict/precondition failure theo contract, repository giữ local draft và base revision, tải bản server mới, rồi:

- Nếu thay đổi độc lập theo field và domain cho phép, merge có kiểm tra.
- Nếu cùng trường hoặc có rủi ro an toàn, trình bày hai bản để người dùng/role có thẩm quyền quyết định.
- Tạo **ý định cập nhật mới** với base revision phù hợp sau khi giải quyết; không tái dùng OP-501 với payload mới nếu OP-501 đã gửi hoặc có thể đã commit.

Không tự quyết định “máy nào có timestamp lớn hơn sẽ thắng”.

### 22.8. Account switching tại t8

Khi U-17 logout, chặn private UI, pause/khóa outbox U-17, tăng session generation để callback U-17 không ghi đè UI U-28. Cache/draft U-17 được giữ riêng, khóa hoặc xóa theo policy; **không cho U-28 thấy hoặc sync nó bằng token U-28**. Remote revocation là bước cần server; local signout phải có hiệu lực ngay kể cả offline.

### 22.9. Test và metric phù hợp

Một bộ nghiệm thu tối thiểu gồm: (1) mở JOB-101 khi airplane mode; (2) không có cache thì không báo danh sách server rỗng; (3) local draft sống sau process death; (4) timeout sau server commit không tạo duplicate; (5) revision conflict giữ draft; (6) logout/login U-28 không rò data; (7) file ảnh mất/đầy bộ nhớ được báo lỗi; (8) OS delay worker không làm mất outbox.

Hai metric giá trị: **tỷ lệ công việc vẫn hoàn tất phần local khi offline** và **thời gian tới nội dung dùng được từ cache**. Hai metric chất lượng: **tỷ lệ local save failure** và **tuổi pending outbox/tỷ lệ duplicate-confirmed business operations**. Không dùng những số liệu này thay cho kiểm tra quyền riêng tư hoặc chứng minh server đã commit.

### 22.10. Một sơ đồ giải tham khảo

~~~mermaid
flowchart TB
    Start[User tải JOB-101/202 trước khi đi] --> Cache[(Local DB + file cache)]
    Cache --> Read[Đọc phiếu khi offline]
    Read --> Draft[Nhập checklist/số đo/ảnh]
    Draft --> Commit{Local commit thành công?}
    Commit -->|Không| SaveError[Lỗi lưu local, giữ input và cho sửa]
    Commit -->|Có| Local[Đã lưu trên thiết bị]
    Local --> Queue[Outbox OP-501 + frozen payload]
    Queue --> Net{Có điều kiện sync và phiên đúng?}
    Net -->|Chưa| Queue
    Net -->|Có| Server[Backend verify owner, revision, idempotency]
    Server -->|ACK| Synced[Đã đồng bộ]
    Server -->|Timeout/mất ACK| Unknown[Không rõ kết quả: tra cứu/retry cùng OP-501]
    Server -->|Conflict| Conflict[Giữ draft, cần xử lý]
    Server -->|Forbidden| Denied[Chặn gửi; xử lý quyền]
    Unknown --> Net
~~~

Nhánh `Queue → Queue` là **chờ và lên lịch lại**, không có nghĩa tạo vòng lặp liên tục khi offline. Thời gian chạy phụ thuộc scheduler và chính sách network/energy. Các bước phê duyệt cuối **không nằm trong flow offline này**; phải có bước server transaction riêng.

## 23. Mẫu quyết định tính năng offline để dùng trong dự án thật

Khi đánh giá một chức năng, có thể điền mẫu ngắn sau trong backlog hoặc architectural decision record:

~~~text
Feature ID / tên:
User journey bị ảnh hưởng:
Nhóm người dùng / vai trò:
Tần suất offline quan sát được:
Tác hại nếu không có offline:

Offline capability chọn:
  [ ] Chỉ đọc cache
  [ ] Lưu draft local
  [ ] Queue operation có xác nhận sau
  [ ] Server-only
  [ ] Defer

Dữ liệu cần mang theo:
  Owner/tenant:
  Độ tươi/version/TTL:
  Dung lượng ước tính:
  Storage/backup/retention policy:

Điều kiện G0/G1/G2:
  Authorization/offline access policy:
  Conflict/revision policy:
  Idempotency/status lookup:
  Lời hứa UI khi chưa server ACK:

Android/iOS adapter cần:
Background/foreground behavior:
Metric/telemetry không lộ PII:
Test bắt buộc:
Tiêu chí nghiệm thu:
Các phụ thuộc backend chưa hoàn thành:
Decision: REQUIRED / LIMITED / ONLINE / DEFER
Owner và ngày xem xét lại:
~~~

Mẫu này ngăn quyết định “offline-first vì đối thủ cũng có” trở thành một yêu cầu mơ hồ. Việc một chức năng được đánh dấu REQUIRED phải kèm **dữ liệu sẵn có, UX đúng, policy quyền, độ bền và test**, không chỉ dòng text trong tài liệu roadmap.

### 23.1. Ví dụ quyết định ngắn cho F3

**F3 — Lưu bản nháp:** kỹ thuật viên cần tiếp tục nhập biên bản khi mất mạng; local save phải bền qua restart, account-scoped, không phụ thuộc server tại lúc nhập. UI báo “Đã lưu trên thiết bị”, không “Đã nộp”. Khi còn mạng, repository có thể queue sync theo policy; nếu backend chưa hỗ trợ, chỉ cho gửi thủ công. **Decision: OFFLINE_REQUIRED cho local draft**, không mặc định offline submission đã hoàn chỉnh.

### 23.2. Ví dụ quyết định ngắn cho F6

**F6 — Phê duyệt cuối:** xác thực quyền quản lý, xác nhận revision không xung đột và ghi audit/transaction đòi máy chủ có thẩm quyền. UI có thể hiển thị form xem xét offline với cảnh báo version, nhưng không phát `Approved` trước ACK. **Decision: ONLINE_REQUIRED cho hiệu lực duyệt cuối**.

## 24. Sai lầm thường gặp khi chọn chức năng offline

| Sai lầm | Vì sao nguy hiểm? | Cách khắc phục |
|---|---|---|
| Đánh dấu cả màn hình “offline” thay vì từng hành động. | Một trang có đọc cache nhưng cũng có phê duyệt cuối cần server. | Lập inventory theo user action; chọn capability từng nút. |
| Chỉ ưu tiên tính năng dễ cache. | Bỏ sót việc **lưu draft** quan trọng nhất cho người dùng. | Đánh giá tác động mất công việc và hành trình thực. |
| Cho điểm cao thì cho chạy offline bất kể rủi ro. | Một thao tác tài chính/duyệt có thể cần state authoritative. | Dùng G0/G1/G2 trước công thức điểm. |
| Gọi offline-first là “không bao giờ cần Internet”. | Người dùng bị hứa quyền, dữ liệu và kết quả server không thể xác minh. | Phân biệt local capability với server completion. |
| Coi Wi-Fi connected là API đã sẵn sàng. | Captive portal/DNS/TLS/server errors vẫn xảy ra. | Test request thật và map error; network monitor chỉ là hint. |
| Dùng HTTP cache như source of truth cho draft chưa sync. | Eviction làm mất dữ liệu do user tạo. | Draft/outbox ở durable store khác cache có thể tải lại. |
| Lưu draft trong `remember`/`@State` và báo “đã lưu”. | Process death mất dữ liệu. | Commit vào Room/SQLite/Core Data/SwiftData phù hợp, báo sau thành công. |
| Ghi note thành công nhưng không ghi outbox trong cùng transaction. | Có dữ liệu nhưng không thể sync, hoặc worker thiếu payload. | Transaction draft + outbox; quản lý file attachments riêng. |
| Dùng operation ID mới mỗi retry. | Timeout sau server commit có thể tạo duplicate. | Giữ frozen payload + cùng operation ID, backend idempotency. |
| Gửi request từ UI render/lifecycle callback. | Recomposition/onAppear/onResume sinh thêm side effect. | Explicit user command và state holder/coordinator có identity. |
| Hủy coroutine/URLSession rồi nói đã rollback. | Server có thể đã commit. | Unknown/reconciliation hoặc backend cancel API có xác nhận. |
| Coi `202 Accepted` là hoàn tất nghiệp vụ. | Server chỉ có thể mới xếp hàng để xử lý. | Theo dõi processing/committed theo API contract. |
| Server chỉ SELECT key rồi INSERT record. | Hai retry đồng thời có thể cùng commit. | Atomic claim/unique constraint, xử lý crash/recovery. |
| Coi WorkManager/BGTaskScheduler chạy ngay khi mạng trở lại. | OS trì hoãn, outbox bị kẹt nếu app không có recovery. | Durable queue, foreground resume, monitoring pending age. |
| Dùng `UniqueWork(KEEP)` rồi tin mọi item mới được xử lý. | Item thêm khi worker sắp kết thúc có thể bị bỏ qua. | Drain/re-enqueue strategy theo trạng thái queue thực. |
| Coi `NWPathMonitor.satisfied` là server chắc đã nhận. | Network path không biết business transaction. | ACK/status lookup/retry contract là nguồn xác nhận. |
| Dùng timestamp client quyết định last-write-wins cho mọi field. | Clock skew, mất dữ liệu công việc quan trọng. | Revision/ETag, merge theo domain hoặc human review. |
| Đọc “không tìm thấy trong cache” thành “không tồn tại trên server”. | Dữ liệu chưa được tải/cũ. | Ghi rõ phạm vi local search và completeness. |
| Tự động xóa draft khi quá cache TTL. | Mất bản duy nhất của người dùng. | Tách lifecycle của cache, draft và outbox. |
| Xóa file ảnh sau khi queue nhưng trước upload ACK. | Không còn file để gửi. | Quản lý file lifetime và transaction metadata/cleanup. |
| Cho mọi thao tác offline dùng token của account mới nhất. | Rò dữ liệu U-17 sang U-28, sai quyền. | Account/tenant binding theo operation; pause khi logout. |
| Hiện danh sách cache nhạy cảm sau khi role bị revoke. | Có thể vi phạm chính sách truy cập. | Offline access policy, expiry/lock và revalidation phù hợp. |
| Dùng một nhãn “Đã lưu” cho local và server. | User tưởng người khác đã nhận dữ liệu. | Thông báo rõ “thiết bị/chờ/server ACK”. |
| Không có lối xử lý CONFLICT/UNKNOWN. | Outbox kẹt vĩnh viễn, người dùng không biết làm gì. | Status lookup, support path, conflict UI hoặc policy retry. |
| Luôn tải toàn bộ ảnh trước khi rời văn phòng. | Lãng phí mạng/pin/bộ nhớ, có thể chứa dữ liệu nhạy cảm. | Prefetch theo nhu cầu, quota và trạng thái “sẵn sàng”. |
| Chỉ test airplane mode. | Bỏ timeout sau commit, account switching, crash và multi-worker races. | Unit/integration/device matrix, test điều khiển thứ tự sự kiện. |
| Chọn một database vì “chuẩn công ty” mà không xét migration. | Bảo trì khó, dữ liệu offline của user có nguy cơ không đọc được sau upgrade. | Schema/version/migration/backup/recovery trong quyết định công nghệ. |
| Báo đồng bộ thành công dựa trên số request gửi. | Nhiều HTTP calls không đồng nghĩa nhiều operation; một call có thể timeout sau commit. | Phân biệt request attempts, logical operations và server records. |

## 25. Checklist cho đội sản phẩm, mobile, backend và QA

### 25.1. Sản phẩm và lựa chọn phạm vi

- [ ] Có danh sách **user journeys** được ưu tiên theo mức độ mất kết nối thực.
- [ ] Mỗi feature được phân loại theo **hành động**, không gắn một Boolean offline cho cả screen.
- [ ] Đã vượt **cửa G0/G1/G2** hoặc ghi rõ lý do chưa thể cam kết.
- [ ] Có quyết định **OFFLINE_REQUIRED / OFFLINE_LIMITED / ONLINE_REQUIRED / DEFER** và owner.
- [ ] Phạm vi **P0 có giá trị độc lập** dù đồng bộ tự động chưa sẵn sàng.
- [ ] Có lời hứa UX cho local save, pending, server ACK, conflict, unknown.
- [ ] Có chính sách tài khoản/vai trò, độ tươi và thời hạn dữ liệu local.
- [ ] Đã tính dung lượng/ảnh/network quota trên thiết bị hạn chế.
- [ ] Có đường xử lý khi data chưa tải, không thể sync hoặc bị xung đột.

### 25.2. Thiết kế dữ liệu và backend

- [ ] Phân biệt **cache có thể tải lại** và **draft/outbox là dữ liệu gốc chưa sync**.
- [ ] Local writes có transaction và stable IDs; file attachments có lifetime phù hợp.
- [ ] Mapping localId ↔ serverId sau ACK không tạo bản ghi thứ hai trong UI.
- [ ] Mỗi operation có ID, owner, frozen payload, revision/status rõ.
- [ ] API có idempotency/unique constraints/reconciliation cho thao tác cần retry.
- [ ] Có optimistic concurrency/version/ETag hoặc rule conflict minh bạch.
- [ ] Phân loại 401/403/409/422/429/5xx/timeout theo endpoint contract.
- [ ] Không dùng HTTP 202 để báo business action đã hoàn tất nếu server còn processing.
- [ ] Có kế hoạch khi idempotency TTL hết mà operation chưa được xác nhận.
- [ ] Có cleanup/retention và migration cho cả pending operations, không chỉ records đã sync.

### 25.3. Android

- [ ] Room/DAO/transaction và migrations phù hợp; Flow quan sát query theo account.
- [ ] ViewModel không giữ bản duy nhất của draft khi app có thể bị kill.
- [ ] Composable/Fragment render state, không gửi POST trong recomposition/onBindViewHolder.
- [ ] WorkManager có network constraints/backoff và không hứa chạy đúng giờ.
- [ ] Sync coordinator có claim/lease và resume cho outbox khi worker bị dừng.
- [ ] Worker không gửi dữ liệu bằng token của account khác.
- [ ] Có test process death, permission, thiếu dung lượng và background restrictions.
- [ ] Ảnh lưu ở vùng bền vững và được xóa/giữ đúng retention.

### 25.4. iOS/iPadOS

- [ ] Core Data/SQLite/SwiftData storage có transaction và migration strategy.
- [ ] `URLSession` dùng đúng timeout/cancel semantics; không suy ra cancel là server rollback.
- [ ] `BGTaskScheduler`/background URLSession được dùng theo khả năng OS và loại transfer.
- [ ] Tồn tại lối tiếp tục pending work khi app foreground trở lại.
- [ ] SwiftUI `body`/UIKit cell không tự thực hiện business side effect.
- [ ] File attachments không chỉ nằm ở directory tạm dễ bị dọn.
- [ ] iPad multiple scenes và account/session changes không trộn UI của hai owner.
- [ ] Test URLSession offline/slow response, app termination và data protection.

### 25.5. Bảo mật, UX và phát hành

- [ ] Dữ liệu offline được partition theo user/tenant và bảo vệ theo threat model.
- [ ] Logout làm local private access hết hiệu lực ngay, còn remote revoke có trạng thái riêng.
- [ ] 401/403 không được che bằng “offline mode” để vượt quyền.
- [ ] Cache freshness/version được hiển thị, nhất là nội dung ảnh hưởng an toàn.
- [ ] Pending/unknown/conflict accessible bằng text, không chỉ màu/icon.
- [ ] Không log token, ảnh, form JSON, định vị nhạy cảm hoặc nội dung cá nhân.
- [ ] Có quota, cleanup và lối phục hồi khi local save thất bại.
- [ ] Ma trận test chứa **response lost after commit** và **account switching**, không chỉ airplane mode.
- [ ] Pilot có metric cho local save, sync age, conflicts, cache staleness và business duplicates.
- [ ] Đội vận hành có quy trình xử lý outbox pending lâu, conflict và lỗi migration sau update.

## 26. Câu hỏi tự kiểm tra và gợi ý đáp án

### Câu hỏi

**Câu 1.** Vì sao việc hỏi “Màn hình chi tiết có chạy offline không?” thường kém chính xác hơn hỏi “Những hành động nào trên màn hình chạy offline được”?

**Câu 2.** Phân biệt offline-first, cache HTTP và một bản nháp đã được lưu trên thiết bị nhưng chưa có trên server.

**Câu 3.** Thiết bị báo Wi-Fi connected. Có thể khẳng định API đang hoạt động hoặc một POST đã commit chưa?

**Câu 4.** F1 xem phiếu đã tải và F6 phê duyệt nghiệm thu cùng nằm trong một ứng dụng. Tại sao kết quả lựa chọn offline của chúng có thể khác nhau?

**Câu 5.** Nếu một tính năng được điểm ưu tiên cao nhưng không có backend idempotency và conflict policy, có thể triển khai auto-retry mọi thao tác ghi không?

**Câu 6.** Trong công thức `P = 3V + 2O + 2F − 3R − 2C`, V/O/F/R/C có ý nghĩa gì? Điểm cao có thể ghi đè điều kiện G0/G1/G2 không?

**Câu 7.** Tại sao một kỹ thuật viên không tìm thấy JOB-202 trong local search chưa đủ để kết luận JOB-202 không tồn tại trên server?

**Câu 8.** Khi F3 “Lưu draft” trả kết quả thành công, điều gì app có thể cam kết? Có được nói “quản lý đã nhận” không?

**Câu 9.** Tại sao nên ghi draft và outbox trong cùng một transaction database?

**Câu 10.** Một POST tạo biên bản đã commit trên server nhưng response bị mất. Client cần xử lý gì để không tạo bản ghi trùng?

**Câu 11.** User chỉnh payload sau khi operation đã có thể được gửi. Có được retry idempotency key cũ với payload mới không?

**Câu 12.** `Job.cancel()` trên Android và `Task.cancel()` trên iOS có chứng minh server đã rollback operation không?

**Câu 13.** Một thiết bị offline chỉnh JOB-101 theo revision 7, server đã lên revision 8. Khi sync, có thể chọn “bản đến cuối thắng” cho mọi trường không?

**Câu 14.** WorkManager trên Android hoặc BGTaskScheduler trên iOS có thể bảo đảm đúng 9:00 sáng mai sẽ đồng bộ hết không?

**Câu 15.** Giải thích vì sao `NWPathMonitor.satisfied` hoặc `NET_CAPABILITY_INTERNET` không đủ để xác nhận giao dịch thành công.

**Câu 16.** Ứng dụng cần lưu 2 phiếu, 4 ảnh/phiếu, 3 MB/ảnh. Dung lượng ảnh tối đa theo giả định là bao nhiêu, đã tính database/thumbnail chưa?

**Câu 17.** Tại sao app không được xóa ảnh local đang là bản duy nhất khi đã **enqueue upload** nhưng chưa nhận server ACK?

**Câu 18.** U-17 logout và U-28 login khi outbox của U-17 còn chờ. Những điều gì phải được ngăn chặn?

**Câu 19.** Một danh sách cache có 8 phiếu, refresh server trả 503. UI nên hiển thị “Không có công việc” hay một trạng thái khác?

**Câu 20.** Câu “Đã đồng bộ” khác “Đã lưu trên thiết bị” như thế nào về khả năng kiểm chứng?

**Câu 21.** Nêu hai metric đo giá trị offline cho người dùng và hai metric đo rủi ro mất dữ liệu/sync.

**Câu 22.** Nếu công ty chưa thể hỗ trợ offline upload an toàn, có thể phát hành một bản P0 hữu ích không? Phạm vi tối thiểu là gì?

### Gợi ý đáp án

1. Một màn hình có nhiều hành động với yêu cầu authority khác nhau: đọc cache, sửa draft local, gửi command và phê duyệt cuối. Chọn theo **từng capability** giúp không mở sai quyền.
2. Offline-first là **thiết kế trải nghiệm/nguồn dữ liệu khi mạng không có**. HTTP cache là representation có thể tải lại; draft chưa sync là **dữ liệu người dùng tạo**, có thể chỉ tồn tại local nên cần persistence/backup khác.
3. Không. Network path có thể tới captive portal hoặc API lỗi; trạng thái **server ACK/operation status** mới xác định kết quả nghiệp vụ.
4. F1 dùng local data đã được phép cache theo freshness policy; F6 cần server role, revision và transaction ở thời điểm duyệt. F6 phải **ONLINE_REQUIRED cho hiệu lực cuối**.
5. Không. Điểm chỉ xếp hạng các phương án **đã qua cửa an toàn**. Có thể cho lưu draft hoặc queue có hạn chế, nhưng không hứa retry an toàn/đã commit khi backend chưa hỗ trợ.
6. V là giá trị, O là nhu cầu offline, F là khả thi, R là rủi ro, C là chi phí. **Không**, cửa G0/G1/G2 áp dụng trước công thức; các trọng số chỉ là minh họa.
7. Local search chỉ tìm **dữ liệu đã tải**, có thể thiếu JOB-202 hoặc cache cũ. Phải nói rõ phạm vi kết quả.
8. Cam kết draft tồn tại trên thiết bị sau khi local commit và có thể khôi phục theo policy; **không** suy ra quản lý/server đã nhận.
9. Nếu chỉ một phần được commit, draft có thể không có operation gửi hoặc outbox có thể tham chiếu dữ liệu không tồn tại; transaction giúp nhất quán.
10. Giữ operation ID và payload bất biến, tra cứu/retry theo backend idempotency/status contract; không tạo key mới chỉ vì timeout.
11. Không khi operation cũ đã có thể tới server; cần giải quyết operation đó và tạo intent/revision mới theo policy. Reuse key sai payload có thể bị backend từ chối.
12. Không. Cancel client là tín hiệu dừng chờ/thao tác local; server có thể đã nhận hoặc commit. Cần status reconciliation/cancel API có xác nhận nếu muốn hủy nghiệp vụ.
13. Không. Với số đo/ghi chú quan trọng, cần revision/ETag và merge domain hoặc user review; client timestamps có thể lệch và last-write-wins làm mất dữ liệu.
14. Không. OS lên lịch theo tài nguyên/điều kiện và có thể trì hoãn hoặc dừng; cần persistent outbox và phục hồi khi app foreground.
15. Đó là khả năng đường truyền, không phải chứng cứ server reachable, session hợp lệ hoặc operation committed. API response/status là lớp khác.
16. `2 × 4 × 3 = 24 MB` ảnh theo giả định; **chưa** gồm metadata, database, thumbnail, file tạm hoặc overhead.
17. Vì nếu worker/OS fail, file không còn để retry, và không có bản server. Giữ file đến khi ACK hoặc đến quyết định hủy/xóa được xác nhận theo policy.
18. Không cho UI U-28 xem cache U-17, không dùng token U-28 gửi outbox U-17, không để callback U-17 ghi state U-28; giữ/khóa/xóa theo owner/policy logout.
19. Giữ 8 phiếu cache nếu được phép, gắn nhãn **“Chưa làm mới được”**; không biến 503 thành empty state thật.
20. “Đã lưu trên thiết bị” được chứng minh bằng **local persistence**; “Đã đồng bộ” cần **server acknowledgement/operation status đúng contract**.
21. Giá trị: tỷ lệ user đọc/hoàn tất draft offline, thời gian tới nội dung dùng được. Rủi ro: local save failure, tuổi pending outbox, unknown outcome/conflict/duplicate business records.
22. Có. P0 có thể gồm **tải phiếu/checklist, đọc cache có nhãn, điền và lưu draft bền vững, giữ ảnh**, cùng đường gửi thủ công khi có mạng. Không hứa offline submission complete trước khi backend hỗ trợ.

## 27. Tài liệu kỹ thuật và kết luận

### 27.1. Android, Kotlin và dữ liệu ngoại tuyến

- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first) — local data source, đọc dữ liệu offline và cách phối hợp mạng.
- [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer) — repository, nguồn dữ liệu và trách nhiệm dữ liệu.
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture) — phân tách presentation, domain/data.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room) — database, DAO, transactions và migration.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — công việc trì hoãn bền vững, constraints và retry.
- [Android Developers — WorkManager guide](https://developer.android.com/develop/background-work/background-tasks/persistent) — lựa chọn persistent work theo lifecycle.
- [Android Developers — ConnectivityManager](https://developer.android.com/reference/android/net/ConnectivityManager) — tín hiệu tình trạng mạng và callback.
- [Android Developers — Lifecycle-aware coroutines](https://developer.android.com/topic/libraries/architecture/coroutines) — collector và scope gắn lifecycle.
- [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html) — cancellation của coroutine.

### 27.2. iOS, Swift và công việc nền

- [Apple Developer — Core Data](https://developer.apple.com/documentation/coredata) — lưu trữ mô hình dữ liệu, migration và contexts.
- [Apple Developer — SwiftData](https://developer.apple.com/documentation/swiftdata) — persistence model theo deployment target.
- [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession) — network request, upload/download và cancellation.
- [Apple Developer — Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background) — background URLSession và file transfer.
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks) — các loại background task được OS điều phối.
- [Apple Developer — NWPathMonitor](https://developer.apple.com/documentation/network/nwpathmonitor) — quan sát network path.
- [Apple Developer — FileManager](https://developer.apple.com/documentation/foundation/filemanager) — quản lý file và app storage.
- [Apple Developer — Keychain Services](https://developer.apple.com/documentation/security/keychain-services) — bảo vệ credential/secret.
- [Apple Developer — Data Protection](https://developer.apple.com/documentation/security/protecting_data_using_on-disk_encryption) — bảo vệ dữ liệu lưu trên thiết bị theo policy.

### 27.3. HTTP, xung đột và idempotency

- [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — status codes, safe/idempotent methods và semantics.
- [IETF RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — cache, freshness và validation.
- [IETF RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) — error contract cho HTTP API.
- [IETF — Idempotency-Key HTTP Header Field, Internet-Draft](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/) — mục tiêu idempotency cho unsafe requests; kiểm tra **trạng thái tiêu chuẩn hiện hành và hợp đồng từng backend** trước khi dùng.
- [MDN — ETag](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/ETag) — validator và precondition hữu ích cho refresh/conflict.

### 27.4. Giới hạn của các ví dụ

Các số liệu ưu tiên, dung lượng **24 MB**, thời gian **6 giờ**, dữ liệu JOB-101/JOB-202 và operation OP-501 đều là **giả định học tập**. Kotlin/Swift snippets là **mẫu minh họa kiến trúc**, chưa chứa đầy đủ Gradle/SPM dependencies, imports, Room migrations, DI, auth/token lifecycle, conflict resolver, file protection, background registration và test suite. Trước khi đưa vào production phải đối chiếu phiên bản SDK/OS, tiêu chuẩn/backend contract đang áp dụng, thử mạng yếu/thiết bị thực, security review và chính sách dữ liệu của sản phẩm.

Đặc biệt, **không có nền tảng di động nào tự bảo đảm chính xác một lần thực thi business command chỉ bằng scheduler client**. Tính nhất quán phải được thiết kế xuyên suốt local persistence, operation ID, server idempotency, revision và reconciliation. Nếu server không hỗ trợ một lời hứa, giao diện không nên đưa ra lời hứa đó.

**Kết luận:** lựa chọn chức năng hoạt động khi không có kết nối là bài toán **ưu tiên giá trị người dùng trong giới hạn dữ liệu, quyền, tính nhất quán và chi phí vận hành**. Hãy bắt đầu từ hành trình và phân loại **đọc cache, xử lý local, lưu draft, xếp hàng chờ đồng bộ và thao tác bắt buộc trực tuyến** theo từng hành động. Dùng **cửa an toàn G0/G1/G2** trước khi chấm điểm ưu tiên; đưa **đọc phiếu đã tải và lưu nháp bền vững** vào phạm vi cốt lõi khi chúng bảo vệ công việc, còn những quyết định như **phê duyệt cuối** giữ cho backend xác nhận. Sau đó mới chọn Room/WorkManager trên Android, Core Data/SwiftData/BackgroundTasks/URLSession trên iOS và thiết kế repository/outbox phù hợp. Khi UI phân biệt trung thực **đã lưu trên thiết bị**, **chờ đồng bộ**, **không rõ kết quả**, **xung đột** và **đã được server xác nhận**, ứng dụng trở nên hữu ích ngay cả khi kết nối không ổn định mà không đánh đổi sự tin cậy hay an toàn.
