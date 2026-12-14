# Thiết lập trạng thái ban đầu và khôi phục sau khi thực hiện

> **Môi trường và cô lập** — Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Một phép kiểm thử đáng tin cậy cần bắt đầu từ trạng thái đã biết và kết thúc theo cách không làm sai lệch lần chạy tiếp theo. Thiết lập trạng thái ban đầu bảo đảm ứng dụng, dữ liệu, cấu hình và dịch vụ phụ thuộc sẵn sàng theo điều kiện của test. Khôi phục sau thực hiện đưa môi trường về baseline hoặc loại bỏ tài nguyên do test tạo ra. Bài học tập trung vào vòng đời setup–execute–teardown, cô lập giữa các test, lựa chọn chiến lược reset, bảo vệ môi trường dùng chung và xác minh việc khôi phục.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao test cần trạng thái ban đầu xác định và môi trường có thể tái lập.
2. Phân biệt trạng thái môi trường, trạng thái dữ liệu, tiền điều kiện của test và baseline dùng chung.
3. Thiết kế quy trình thiết lập môi trường trước khi chạy test, bao gồm cấu hình, dịch vụ, dữ liệu nền và kiểm tra sức khỏe.
4. Chọn chiến lược cô lập theo test, theo worker, theo suite hoặc theo môi trường.
5. Phân biệt cleanup, reset, rollback, snapshot restore và tái tạo môi trường.
6. Thiết kế teardown để dọn tài nguyên kể cả khi test thất bại hoặc bị hủy.
7. Bảo đảm dữ liệu và tài nguyên của test này không ảnh hưởng test khác, đặc biệt khi chạy song song.
8. Áp dụng mã định danh test run, namespace và quyền giới hạn để quản lý tài nguyên an toàn.
9. Phát hiện môi trường bị drift, dữ liệu tồn dư, dịch vụ phụ thuộc không sẵn sàng và lỗi cleanup.
10. Xây dựng checklist và bằng chứng xác nhận môi trường đã được thiết lập, cô lập và khôi phục đúng.

## 1. Tình huống mở đầu: test hôm nay Pass, ngày mai lại Fail

Một nhóm kiểm thử tính năng giỏ hàng. Test đầu tiên thêm một sản phẩm, cập nhật số lượng và xác nhận tổng tiền. Test chạy thành công.

Test tiếp theo cũng dùng cùng tài khoản và cùng giỏ hàng. Nhưng lần này, test mong đợi giỏ hàng trống khi bắt đầu. Vì test trước không dọn dữ liệu, giỏ hàng vẫn còn sản phẩm. Kết quả tổng tiền sai dù code không thay đổi.

Ở một lần chạy khác, tester kiểm tra chức năng gửi email. Test gửi email vào hộp thư thử nghiệm dùng chung. Một test khác đọc hộp thư và thấy email cũ, nên nhận nhầm đó là email vừa gửi. Khi chạy song song, thứ tự càng khó đoán.

Một vấn đề khác xuất hiện sau khi test thanh toán thất bại: giao dịch sandbox vẫn ở trạng thái chờ, hàng tồn đã bị giữ và một message còn nằm trong queue. Test sau bắt đầu từ một môi trường không còn giống baseline ban đầu.

Những tình huống này không nhất thiết là defect của sản phẩm. Chúng có thể là lỗi thiết lập, cô lập hoặc khôi phục môi trường kiểm thử.

Một vòng kiểm thử đáng tin cậy cần ba phần liên tiếp:

1. **Setup:** chuẩn bị đúng trạng thái và điều kiện cần thiết.
2. **Execute:** chạy phép thử và thu bằng chứng.
3. **Teardown / restore:** dọn tài nguyên do test tạo ra và xác minh môi trường trở lại trạng thái mong muốn.

Nếu bỏ qua một phần, kết quả có thể bị nhiễu bởi trạng thái tồn dư hoặc môi trường không đúng.

## 2. Trạng thái ban đầu và baseline là gì?

### 2.1. Trạng thái ban đầu (initial state)

**Trạng thái ban đầu** là trạng thái thực tế của đối tượng và môi trường tại thời điểm test bắt đầu. Nó bao gồm những điều kiện cần có để thực hiện phép thử.

Ví dụ:

- Ứng dụng đã được triển khai đúng build.
- Database đã chạy migration tương ứng.
- Dịch vụ xác thực sẵn sàng.
- Tài khoản test ở trạng thái ACTIVE.
- Giỏ hàng đang trống.
- Feature flag thanh toán sandbox được bật.
- Queue không chứa message thuộc lần chạy trước.
- Đồng hồ test được đặt ở thời điểm đã xác định.
- Người dùng chưa có session.
- Cache được làm sạch hoặc có nội dung baseline đã biết.

Trạng thái ban đầu cần gắn với mục tiêu cụ thể. Test đăng nhập thành công cần tài khoản hoạt động và chưa có session; test đăng nhập với tài khoản khóa lại cần tài khoản LOCKED.

### 2.2. Baseline môi trường (environment baseline)

**Baseline môi trường** là cấu hình và trạng thái chuẩn đã được xác định cho một môi trường kiểm thử hoặc một lần chạy.

Baseline có thể bao gồm:

- Phiên bản ứng dụng và artifact.
- Phiên bản schema/database.
- Phiên bản dịch vụ phụ thuộc.
- Biến cấu hình và feature flag.
- Tài khoản, vai trò và quyền.
- Cấu hình mạng, DNS, proxy và chứng chỉ.
- Locale, timezone và nguồn đồng hồ.
- Cấu hình queue, cache và storage.
- Dữ liệu nền dùng chung.
- Tài nguyên hạ tầng và giới hạn.
- Chính sách log, trace và giám sát.

Baseline không nhất thiết là một snapshot vật lý duy nhất. Nó có thể được mô tả bằng manifest, cấu hình dưới dạng mã, phiên bản image và bộ seed data.

### 2.3. Baseline không có nghĩa mọi test bắt đầu từ cùng một dữ liệu

Baseline dùng để xác định môi trường chuẩn. Mỗi test vẫn có thể tạo trạng thái riêng từ baseline đó.

Ví dụ:

- Môi trường luôn dùng cùng build và cấu hình.
- Test A tạo tài khoản ACTIVE.
- Test B tạo tài khoản LOCKED.
- Test C tạo tài khoản đã hết hạn xác minh.

Các test có thể dùng chung baseline môi trường nhưng cần dữ liệu và trạng thái riêng. Không nên chia sẻ một đối tượng có thể thay đổi giữa nhiều test nếu không có cơ chế cô lập.

### 2.4. Phân biệt môi trường, dữ liệu và tiền điều kiện

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Môi trường | Phần mềm đang chạy ở đâu và với cấu hình nào? | Staging, build 2.4.1, database schema v18 |
| Baseline | Trạng thái chuẩn nào được xem là điểm xuất phát? | Image đã triển khai, feature flag, seed data và cấu hình được xác nhận |
| Dữ liệu test | Đối tượng và giá trị nào được dùng? | Tài khoản, đơn hàng, mã giảm giá, giao dịch |
| Tiền điều kiện | Điều gì phải đúng trước test case này? | Tài khoản ACTIVE, chưa đăng nhập, giỏ hàng trống |
| Trạng thái sau test | Điều gì đã thay đổi sau khi chạy? | Có session, đơn hàng mới, message đã gửi |

Một test có thể bị Blocked nếu môi trường chưa sẵn sàng, dù dữ liệu test đã được tạo. Ngược lại, môi trường có thể khỏe mạnh nhưng tiền điều kiện dữ liệu không đúng.

## 3. Những thành phần cần thiết lập trước khi chạy test

### 3.1. Artifact và phiên bản phần mềm

Cần xác định:

- Build hoặc release candidate cần kiểm thử.
- Commit, image tag hoặc artifact ID.
- Phiên bản frontend và backend.
- Phiên bản schema và migration.
- Phiên bản runtime, framework và dependency quan trọng.
- Cấu hình build và feature flag.
- Dấu hiệu nhận biết build đang chạy thực tế.

Không nên chỉ ghi “staging mới nhất”. Khi môi trường tự cập nhật, hai lần chạy có thể vô tình dùng hai build khác nhau. Cần lưu version cụ thể vào kết quả test.

### 3.2. Cấu hình ứng dụng

Cấu hình có thể ảnh hưởng trực tiếp đến hành vi:

- Endpoint của dịch vụ phụ thuộc.
- Timeout và retry.
- Feature flag.
- Ngưỡng nghiệp vụ.
- Giới hạn upload hoặc kích thước request.
- Locale và timezone.
- Chính sách xác thực.
- Cấu hình cache.
- Chế độ sandbox/mock.
- Giới hạn tốc độ và quota.

Cấu hình cần được quản lý theo môi trường và phiên bản. Không để tester phải chỉnh thủ công một biến quan trọng mà không ghi lại.

### 3.3. Database và schema

Trước khi test:

- Database có thể kết nối.
- Schema đúng phiên bản.
- Migration đã hoàn tất.
- Index, constraint và trigger cần thiết sẵn sàng.
- Tài khoản database có quyền phù hợp.
- Seed data được nạp đúng phiên bản.
- Dữ liệu nền không bị thay đổi ngoài dự kiến.

Nếu test kiểm tra migration, điểm xuất phát phải là schema và dữ liệu phiên bản cũ đã xác định. Không thể kiểm tra nâng cấp bằng một database đã được nâng sẵn.

### 3.4. Dịch vụ phụ thuộc và tích hợp

Liệt kê các thành phần mà test cần:

- Identity provider.
- Payment sandbox.
- Email/SMS sandbox.
- Object storage.
- Message broker.
- Search service.
- Cache.
- Dịch vụ vận chuyển giả lập.
- API bên ngoài.

Với mỗi phụ thuộc, xác định:

- Endpoint và phiên bản.
- Cách xác thực.
- Trạng thái sẵn sàng.
- Dữ liệu hoặc tài khoản thử.
- Timeout và cách mô phỏng lỗi.
- Cách reset trạng thái nếu test có side effect.

Một dịch vụ ngoài đang gián đoạn có thể làm test bị Blocked. Không nên ghi Fail sản phẩm nếu chưa xác minh điều kiện phụ thuộc.

### 3.5. Tài khoản, vai trò và quyền

Tài khoản test cần được chuẩn bị theo mục tiêu:

- Vai trò khách hàng.
- Nhân viên hỗ trợ.
- Quản trị viên.
- Người dùng chỉ đọc.
- Người dùng thuộc tenant khác.
- Tài khoản đã khóa hoặc hết hạn.

Không nên dùng tài khoản quản trị chung cho mọi test. Nếu mục tiêu là kiểm tra quyền, tài khoản cần có đúng quyền của vai trò được kiểm tra.

### 3.6. Mạng, thời gian và locale

Cần ghi nhận các điều kiện có thể làm thay đổi kết quả:

- DNS, proxy, VPN và firewall.
- Băng thông và độ trễ.
- Chứng chỉ và giao thức.
- Thời gian hệ thống và timezone.
- Locale và định dạng số/ngày.
- Đồng hồ giả lập nếu test phụ thuộc thời gian.
- Cấu hình retry khi mất kết nối.

Ví dụ, test hết hạn phiên cần xác định mốc thời gian server dùng làm căn cứ. Nếu chỉ thay đồng hồ trên trình duyệt, chưa chắc đã thay đổi thời điểm mà backend sử dụng.

## 4. Quy trình thiết lập trạng thái ban đầu

Một quy trình setup tốt biến các điều kiện rời rạc thành một bước có thể lặp lại và xác minh.

~~~mermaid
flowchart TD
    A["Chọn mục tiêu và test run ID"] --> B["Chọn baseline và artifact"]
    B --> C["Tạo / kiểm tra môi trường"]
    C --> D["Triển khai ứng dụng và migration"]
    D --> E["Thiết lập cấu hình và dịch vụ phụ thuộc"]
    E --> F["Nạp seed data và tạo tài nguyên riêng"]
    F --> G["Kiểm tra health và tiền điều kiện"]
    G --> H{"Setup đạt?"}
    H -- "Có" --> I["Bắt đầu thực thi test"]
    H -- "Không" --> J["Đánh dấu Blocked, ghi nguyên nhân"]
~~~

### 4.1. Bước 1 — Xác định mục tiêu và phạm vi

Trước khi tạo môi trường, xác định:

- Test suite hoặc test case nào sẽ chạy.
- Cấp độ và loại kiểm thử.
- Nền tảng và phiên bản cần dùng.
- Các dịch vụ phụ thuộc.
- Dữ liệu và quyền cần thiết.
- Điều kiện cần được cô lập.
- Những side effect có thể phát sinh.

Setup quá rộng làm tăng thời gian và chi phí. Setup quá hẹp có thể thiếu phụ thuộc cần thiết.

### 4.2. Bước 2 — Chọn baseline cụ thể

Ghi lại artifact, cấu hình, schema, dependency và dữ liệu nền. Có thể dùng:

- Container image đã version hóa.
- Snapshot database.
- Manifest môi trường.
- Infrastructure as Code.
- Bộ seed data có version.
- Cấu hình feature flag đã lưu.

Baseline cần có định danh để khi test fail, nhóm có thể tạo lại cùng điều kiện.

### 4.3. Bước 3 — Tạo hoặc làm sạch môi trường

Tùy kiến trúc, nhóm có thể:

- Tạo môi trường ephemeral mới.
- Khôi phục snapshot.
- Reset database test.
- Dùng namespace hoặc schema riêng.
- Khởi động container và service phụ thuộc.
- Kiểm tra tài nguyên và quyền truy cập.

Trước khi reset, phải xác định đúng môi trường và phạm vi dữ liệu. Không dùng thao tác reset rộng trên môi trường dùng chung nếu có dữ liệu của nhóm khác.

### 4.4. Bước 4 — Triển khai và xác minh phiên bản

Sau khi deploy:

- Kiểm tra build ID.
- Xác minh service version.
- Xác nhận migration.
- Kiểm tra health endpoint.
- Kiểm tra log khởi động.
- Xác minh feature flag.
- Kiểm tra kết nối tới phụ thuộc.

Việc pipeline báo deploy thành công chưa đủ để khẳng định toàn bộ thành phần đã sẵn sàng.

### 4.5. Bước 5 — Chuẩn bị cấu hình và dữ liệu nền

Nạp dữ liệu dùng chung cần thiết, ví dụ:

- Danh mục sản phẩm.
- Loại tiền tệ.
- Vai trò chuẩn.
- Cấu hình cửa hàng.
- Mã quốc gia.
- Dữ liệu tham chiếu.

Dữ liệu riêng cho từng test nên được tạo với ID hoặc namespace riêng. Tránh nạp một tài khoản hoặc một giỏ hàng dùng chung nếu nhiều test có thể thay đổi nó.

### 4.6. Bước 6 — Kiểm tra health và tiền điều kiện

Trước khi bắt đầu suite, xác minh:

- Ứng dụng phản hồi.
- Database và dịch vụ phụ thuộc kết nối được.
- Tài khoản và quyền đúng.
- Dữ liệu cần thiết tồn tại.
- Queue và cache ở trạng thái dự kiến.
- Đồng hồ và cấu hình môi trường đúng.
- Không còn tài nguyên tồn dư từ lần chạy trước.

Nếu một tiền điều kiện quan trọng không đạt, dừng test liên quan và ghi Blocked. Không tiếp tục rồi gán kết quả sai cho sản phẩm.

## 5. Cô lập môi trường và test

**Cô lập (isolation)** giúp một test hoặc một lần chạy không làm thay đổi kết quả của test khác ngoài những tương tác được chủ đích kiểm tra.

Cần xem xét nhiều lớp cô lập, vì chỉ tách dữ liệu database có thể chưa đủ nếu các test vẫn dùng chung queue, email inbox, cache hoặc tài khoản.

### 5.1. Cô lập theo test case

Mỗi test case có dữ liệu và tài nguyên riêng. Đây là mức cô lập tốt cho các test có thể chạy độc lập.

Ví dụ:

- Mỗi test tạo một giỏ hàng riêng.
- Mỗi test có order ID riêng.
- Mỗi test dùng mailbox riêng hoặc lọc bằng correlation ID.
- Mỗi test tạo token/session riêng.

Ưu điểm là test có thể chạy lặp và song song. Chi phí tạo dữ liệu có thể tăng, vì vậy cần factory hoặc fixture hiệu quả.

### 5.2. Cô lập theo test worker

Mỗi worker hoặc tiến trình thực thi có namespace riêng:

- Database schema riêng.
- Tenant riêng.
- Queue prefix riêng.
- Bucket/path riêng.
- Tài khoản riêng.
- Port hoặc service container riêng.

Cách này hữu ích khi test framework chạy nhiều worker đồng thời. Cần bảo đảm worker không dùng chung tài nguyên có thể thay đổi.

### 5.3. Cô lập theo suite

Một suite có thể dùng một baseline chung và tạo dữ liệu riêng cho từng ca. Sau khi suite kết thúc, môi trường được reset.

Cách này giảm chi phí setup, nhưng cần quản lý phụ thuộc và thứ tự. Nếu một test làm thay đổi baseline dùng chung, các test sau có thể bị ảnh hưởng.

### 5.4. Cô lập theo môi trường

Mỗi nhóm hoặc mỗi pipeline có một môi trường độc lập:

- Namespace/container riêng.
- Database riêng.
- Service mock riêng.
- Cấu hình riêng.
- Quyền truy cập riêng.

Môi trường ephemeral theo pull request hoặc test run có thể giảm xung đột giữa các nhóm. Tuy nhiên, cần kiểm soát chi phí, thời gian tạo và cleanup tài nguyên.

### 5.5. Ma trận mức cô lập

| Mức cô lập | Phạm vi tách biệt | Phù hợp khi | Rủi ro nếu dùng sai |
| --- | --- | --- | --- |
| Theo test | Dữ liệu và tài nguyên riêng từng test | Test độc lập, chạy song song | Tạo nhiều tài nguyên, setup tốn thời gian |
| Theo worker | Namespace hoặc service riêng từng worker | Test runner song song | Rò rỉ giữa worker nếu có phụ thuộc dùng chung |
| Theo suite | Baseline chung trong một suite | Suite có setup/teardown tập trung | Test phụ thuộc thứ tự và trạng thái trước |
| Theo môi trường | Hạ tầng riêng cho nhóm hoặc pipeline | Nhiều nhóm, tích hợp phức tạp | Chi phí hạ tầng và quản lý vòng đời |

Không phải lúc nào cũng cần cô lập ở mức cao nhất. Chọn mức phù hợp với rủi ro, khả năng chia sẻ và yêu cầu song song.

## 6. Các nguồn gây nhiễm trạng thái giữa test

### 6.1. Database

Một test tạo hoặc sửa bản ghi mà không cleanup có thể làm thay đổi kết quả test sau. Ngoài bảng chính, cần xét:

- Bảng liên quan.
- Trigger và audit log.
- Sequence hoặc auto-increment.
- Transaction chưa commit.
- View hoặc materialized view.
- Job đồng bộ dữ liệu.

### 6.2. Cache và session

Cache có thể giữ dữ liệu cũ sau khi database đã reset. Session có thể còn hiệu lực dù test mong đợi người dùng đã đăng xuất.

Cần xác định cache key, TTL, invalidation và cách thu hồi session/token. Xóa toàn bộ cache dùng chung có thể ảnh hưởng nhóm khác; nên xóa theo namespace hoặc key của test.

### 6.3. Queue và background job

Message hoặc job có thể tiếp tục chạy sau khi test kết thúc. Nó có thể cập nhật dữ liệu đã cleanup hoặc gửi thông báo trễ.

Cần:

- Gắn correlation ID hoặc test run ID.
- Kiểm soát consumer.
- Chờ điều kiện hoàn tất với timeout rõ.
- Dọn message test theo cơ chế an toàn.
- Xác minh dead-letter queue nếu có.
- Không xóa message của nhóm khác.

### 6.4. File, object storage và tài nguyên bên ngoài

Test upload có thể để lại file; test tạo báo cáo có thể để lại artifact; test thanh toán sandbox có thể để lại giao dịch.

Dùng prefix hoặc namespace riêng, lưu ID tài nguyên và dọn theo owner. Với dịch vụ ngoài, chỉ dùng sandbox hoặc mock đã được phê duyệt.

### 6.5. Tài khoản và hạn mức dùng chung

Một test có thể khóa tài khoản, tiêu thụ mã giảm giá một lần, dùng hết quota hoặc thay đổi mật khẩu. Những thay đổi này ảnh hưởng test khác nếu dùng chung danh tính hoặc hạn mức.

Ưu tiên tài khoản riêng theo vai trò và test run. Nếu cần kiểm tra quota dùng chung, hãy tạo kịch bản đồng bộ có chủ đích và khôi phục trạng thái sau đó.

### 6.6. Đồng hồ và cấu hình toàn cục

Thay đổi timezone, clock, locale, feature flag hoặc biến môi trường toàn cục có thể ảnh hưởng nhiều test. Cần ưu tiên cấu hình theo test hoặc theo process, không thay đổi cấu hình dùng chung trong khi suite khác đang chạy.

## 7. Khôi phục sau khi thực hiện là gì?

**Khôi phục (restore)** là quá trình đưa môi trường hoặc tài nguyên về trạng thái đã xác định sau khi test kết thúc, hoặc loại bỏ các thay đổi do test tạo ra để lần chạy tiếp theo có thể bắt đầu từ điều kiện sạch.

Khôi phục có thể là:

- Xóa dữ liệu do test tạo.
- Rollback transaction.
- Khôi phục snapshot.
- Reset cache hoặc session theo namespace.
- Dọn queue và job test.
- Xóa file và resource tạm.
- Đóng tài khoản hoặc thu hồi token.
- Tái tạo container hoặc môi trường ephemeral.
- Khôi phục cấu hình và feature flag.
- Xác minh dịch vụ đã trở lại trạng thái sẵn sàng.

### 7.1. Cleanup và restore khác nhau thế nào?

**Cleanup** thường tập trung vào việc dọn các tài nguyên hoặc dữ liệu mà test đã tạo. **Restore** có ý nghĩa rộng hơn: đưa môi trường về baseline, có thể cần khôi phục cả dữ liệu, cấu hình, service và hạ tầng.

Ví dụ:

- Cleanup: xóa đơn hàng ORD-TEST-123 do test tạo.
- Restore: khôi phục database snapshot, reset queue, xóa cache test và xác minh service health.

Một test nhỏ có thể chỉ cần cleanup. Một suite tích hợp hoặc migration có thể cần restore toàn bộ môi trường.

### 7.2. Teardown là bước trong vòng đời test

Teardown là phần thực hiện cleanup/restore sau test. Nó cần được chạy ngay cả khi test Fail hoặc phát sinh exception.

Một nguyên tắc quan trọng là teardown phải được đăng ký trước hoặc gắn với cơ chế đảm bảo thực thi, ví dụ finally block, fixture finalizer hoặc cleanup hook của framework. Nếu chỉ gọi cleanup ở cuối luồng thành công, test fail giữa chừng sẽ để lại dữ liệu bẩn.

## 8. Các chiến lược khôi phục phổ biến

| Chiến lược | Cách hoạt động | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| Transaction rollback | Thực hiện thay đổi trong transaction rồi rollback | Nhanh, dữ liệu quay về trạng thái trước transaction | Không hoàn tác được side effect ngoài transaction; không phù hợp mọi luồng |
| Delete by test owner | Xóa các tài nguyên có test run ID hoặc owner ID | Dọn có mục tiêu, hỗ trợ môi trường dùng chung | Cần theo dõi đầy đủ tài nguyên và quan hệ |
| Snapshot restore | Khôi phục database hoặc volume về snapshot | Tái lập trạng thái lớn và phức tạp | Tốn thời gian/dung lượng; có thể ảnh hưởng test đang chạy |
| Recreate environment | Hủy môi trường ephemeral và tạo lại | Baseline sạch, giảm drift | Tốn thời gian và chi phí khởi tạo |
| Reset API | Gọi endpoint quản trị test để reset trạng thái | Có thể đóng gói logic dọn | Cần quyền hạn và API được kiểm soát |
| TTL/expiration | Tài nguyên tự hết hạn | Giảm cleanup thủ công | Không phù hợp dữ liệu cần dọn ngay hoặc side effect không thể đảo ngược |
| Compensating action | Thực hiện hành động bù để đảo tác động nghiệp vụ | Phù hợp workflow phân tán | Không phải lúc nào cũng khôi phục chính xác trạng thái ban đầu |

### 8.1. Transaction rollback

Rollback phù hợp khi mọi thay đổi nằm trong transaction có thể kiểm soát. Ví dụ test repository hoặc service ở database hỗ trợ transaction.

Giới hạn:

- Email đã gửi không tự biến mất khi rollback database.
- Message đã publish có thể vẫn được consumer xử lý.
- API ngoài có thể đã tạo giao dịch.
- Một số thao tác DDL hoặc hệ thống không hỗ trợ rollback theo cách mong muốn.

Không nên giả định rollback database đồng nghĩa toàn bộ hệ thống đã được khôi phục.

### 8.2. Delete theo test run ID

Khi tạo tài nguyên, gắn metadata xác định chủ sở hữu:

~~~text
test_run_id = run-2026-12-14-abc
owner_test = CHECKOUT-REG-07
resource_id = order-test-unique-id
~~~

Khi cleanup, chỉ xóa tài nguyên thuộc run hoặc test đó. Cần kiểm tra quan hệ phụ thuộc và thứ tự xóa. Ví dụ có thể phải xóa dòng hàng và vận đơn trước khi xóa đơn, tùy constraint.

Không dùng điều kiện xóa rộng như “xóa mọi đơn trong staging” nếu môi trường được chia sẻ.

### 8.3. Snapshot restore

Snapshot phù hợp khi cần trạng thái phức tạp, lớn hoặc có lịch sử khó tạo lại.

Quy trình thường gồm:

1. Tạo snapshot baseline đã xác minh.
2. Gắn ID/version và thời điểm.
3. Trước test run, khôi phục snapshot vào môi trường riêng.
4. Xác minh schema, dữ liệu và health.
5. Chạy test.
6. Hủy môi trường hoặc khôi phục lại snapshot.

Snapshot cần được bảo vệ như dữ liệu thật nếu chứa thông tin nhạy cảm. Ưu tiên dữ liệu giả lập hoặc ẩn danh.

### 8.4. Tái tạo môi trường ephemeral

Một môi trường ephemeral được tạo cho một test run hoặc pull request rồi hủy sau khi hoàn tất.

Ưu điểm:

- Trạng thái ban đầu rõ.
- Ít xung đột giữa nhóm.
- Có thể version hóa cấu hình.
- Hạn chế dữ liệu tồn dư giữa các lần chạy.

Cần quản lý quota, thời gian tồn tại, log và cleanup kể cả khi pipeline bị hủy. Một môi trường ephemeral bị bỏ quên vẫn tiêu tốn tài nguyên.

### 8.5. Hành động bù trừ

Trong hệ thống phân tán, không thể rollback mọi side effect. Có thể cần hành động bù:

- Tạo giao dịch hoàn tiền sandbox sau giao dịch thanh toán thử.
- Hủy reservation đã tạo.
- Đóng subscription test.
- Xóa file đã upload.
- Hủy lịch gửi thông báo.

Hành động bù không phải lúc nào cũng đưa hệ thống về đúng trạng thái vật lý ban đầu. Cần xác định trạng thái cuối hợp lệ và giữ lại audit trail cần thiết.

## 9. Thứ tự teardown và xử lý lỗi

### 9.1. Dọn theo quan hệ phụ thuộc

Thông thường, tài nguyên phụ thuộc cần được dọn trước tài nguyên cha. Ví dụ:

- Dừng job hoặc consumer test.
- Xử lý message đang chạy.
- Xóa bản ghi phụ thuộc.
- Xóa đối tượng chính.
- Thu hồi credential hoặc session.
- Dọn file và namespace.
- Xác minh trạng thái cuối.

Thứ tự cụ thể phụ thuộc hệ thống. Nếu xóa đối tượng cha trước, có thể để lại bản ghi mồ côi hoặc khiến cleanup không còn đủ thông tin.

### 9.2. Teardown phải chạy khi test thất bại

Mẫu logic minh họa:

~~~text
setup_resources()

try:
    execute_test()
    verify_result()
finally:
    cleanup_resources()
    verify_cleanup()
~~~

Đây là pseudocode mô tả ý tưởng, không phải cú pháp bắt buộc của framework. Trong thực tế, cleanup cần xử lý cả trường hợp setup mới hoàn thành một phần.

### 9.3. Cleanup có thể thất bại

Ví dụ:

- Database tạm mất kết nối.
- API cleanup timeout.
- Queue consumer đang xử lý.
- Resource đã bị xóa trước đó.
- Quyền cleanup hết hạn.
- Snapshot restore không hoàn tất.

Cần thiết kế cleanup có thể chạy lại an toàn (idempotent) khi phù hợp:

- Xóa tài nguyên đã không tồn tại vẫn được xem là trạng thái đã dọn.
- Dùng owner ID để xác định đúng phạm vi.
- Ghi log lỗi và danh sách resource còn sót.
- Có cơ chế retry giới hạn.
- Không retry vô hạn hoặc xóa rộng để “dọn cho xong”.

Nếu cleanup không hoàn tất, ghi nhận môi trường chưa sạch và ngăn test tiếp theo dùng baseline đó cho đến khi được xử lý.

### 9.4. Phân biệt test failure với teardown failure

Một test có thể Fail do sản phẩm, nhưng teardown vẫn thành công. Ngược lại, test có thể Pass nhưng teardown thất bại.

Cần ghi riêng:

- Kết quả test.
- Kết quả setup.
- Kết quả cleanup/restore.
- Trạng thái môi trường sau cùng.

Không ghi toàn bộ suite Pass nếu một bước cleanup quan trọng thất bại và làm nhiễm lần chạy tiếp theo.

## 10. An toàn khi reset môi trường

Reset có thể xóa hoặc thay đổi dữ liệu. Cần bảo vệ phạm vi và quyền thực hiện.

### 10.1. Xác định môi trường và mục tiêu trước khi reset

Trước thao tác reset, xác minh:

- Environment ID hoặc namespace.
- Database/schema/bucket/queue đích.
- Test run ID hoặc owner ID.
- Quyền hiện tại.
- Phạm vi tài nguyên sẽ bị thay đổi.
- Có test khác đang sử dụng hay không.
- Có snapshot hoặc phương án khôi phục không.

Tên “test” trong hostname hoặc database không tự chứng minh đó là môi trường an toàn để xóa.

### 10.2. Nguyên tắc bảo vệ

- Chỉ dùng credential có quyền tối thiểu.
- Chặn thao tác reset trên production bằng policy kỹ thuật.
- Ưu tiên namespace riêng.
- Có allowlist môi trường được phép reset.
- Có dry-run hoặc báo cáo phạm vi trước khi xóa.
- Ghi audit log cho thao tác reset.
- Dùng dữ liệu giả lập hoặc ẩn danh.
- Không đưa secret vào log hoặc test report.
- Xác minh backup/snapshot khi cần.

### 10.3. Reset môi trường dùng chung

Nếu không thể tạo môi trường riêng:

- Lập lịch để tránh xung đột.
- Chia namespace theo team hoặc test run.
- Không reset database/queue/cache toàn cục khi người khác đang dùng.
- Dùng tài nguyên có owner rõ.
- Thông báo và xác nhận cửa sổ reset theo quy trình nhóm.
- Kiểm tra lại baseline sau reset.

Không nên dùng reset toàn cục như cleanup mặc định cho một test case.

## 11. Kiểm tra baseline sau khi khôi phục

Khôi phục chỉ được xem là hoàn tất khi có bằng chứng trạng thái đã đạt.

### 11.1. Những điều cần xác minh

- Tài nguyên do test tạo đã được dọn hoặc đưa về trạng thái quy định.
- Dữ liệu nền vẫn còn và đúng.
- Không còn session/token test ngoài ý muốn.
- Queue và background job không còn công việc test tồn dư.
- Cache không chứa dữ liệu cũ gây nhiễu.
- File và object test đã được xử lý.
- Feature flag và cấu hình toàn cục được khôi phục.
- Dịch vụ health check đạt.
- Phiên bản và schema không bị thay đổi ngoài kế hoạch.
- Không có lỗi teardown chưa được xử lý.

### 11.2. Baseline verification

Có thể dùng các phép kiểm tra sau:

| Thành phần | Bằng chứng xác minh |
| --- | --- |
| Ứng dụng | Health endpoint, build ID và service version |
| Database | Schema version, số lượng seed record và invariant |
| Queue | Không còn message thuộc test run; consumer ở trạng thái sẵn sàng |
| Cache | Namespace test đã được xóa hoặc reset |
| Session | Token thử nghiệm đã thu hồi |
| Storage | Prefix test không còn file ngoài danh sách cần giữ |
| Cấu hình | Feature flag và environment variable khớp manifest |
| Hạ tầng | Container, volume và network test đã dừng hoặc ở trạng thái mong đợi |

Không cần kiểm tra mọi thành phần sau mỗi test nhỏ. Chọn mức xác minh phù hợp với phạm vi side effect và rủi ro.

### 11.3. Ghi nhận baseline fingerprint

Với môi trường cần tái lập cao, có thể lưu fingerprint:

- Build ID.
- Image digest.
- Schema version.
- Config revision.
- Seed data version.
- Service versions.
- Test run ID.
- Timestamp và timezone.

Fingerprint giúp so sánh hai lần chạy và phát hiện môi trường đã drift.

## 12. Ví dụ thực tế: setup và restore cho test giỏ hàng

### 12.1. Mục tiêu

Xác nhận người dùng thêm sản phẩm vào giỏ, thay đổi số lượng và tổng tiền được cập nhật đúng. Mỗi lần chạy cần bắt đầu từ giỏ hàng trống.

### 12.2. Setup

- Xác nhận build và staging.
- Tạo tài khoản test riêng cho test run.
- Tạo sản phẩm có tồn kho đủ.
- Xác nhận giỏ hàng của tài khoản đang trống.
- Xác định giá sản phẩm và tiền tệ.
- Ghi test run ID.
- Kiểm tra API giỏ hàng sẵn sàng.

### 12.3. Execute

1. Đăng nhập.
2. Thêm sản phẩm P-TEST-01.
3. Xác nhận số lượng 1.
4. Tăng số lượng lên 2.
5. Kiểm tra tổng tiền theo giá đã biết.
6. Xóa sản phẩm.
7. Xác nhận giỏ hàng trống.

### 12.4. Teardown

- Đăng xuất và thu hồi session.
- Xóa giỏ hàng nếu còn dữ liệu.
- Xóa tài khoản test nếu được phép.
- Khôi phục tồn kho nếu test có thay đổi.
- Xóa dữ liệu phụ thuộc thuộc test run.
- Xác minh giỏ hàng đã trống.
- Ghi nhận cleanup status.

Nếu mục tiêu là kiểm tra chức năng giỏ hàng, không nên để test trước tạo dữ liệu mà test sau ngầm sử dụng. Mỗi test cần tự chuẩn bị hoặc tham chiếu một fixture bất biến được quản lý rõ.

## 13. Ví dụ thực tế: cô lập email và message queue

### 13.1. Vấn đề

Một suite có ba test gửi email xác nhận. Chúng cùng sử dụng một mailbox. Test A gửi email cho đơn A; test B gửi email cho đơn B; test C kiểm tra email bị từ chối.

Khi chạy song song, test A có thể đọc email của B hoặc test C có thể nhìn thấy email cũ. Kết quả trở nên không xác định.

### 13.2. Thiết kế cô lập

- Mỗi test dùng recipient hoặc mailbox riêng nếu sandbox hỗ trợ.
- Gắn correlation ID vào request.
- Ghi test run ID trong metadata.
- Lọc email theo recipient, subject và correlation ID.
- Xác định timeout chờ email.
- Dọn email hoặc dùng inbox ephemeral.
- Không xóa thư của test khác.

### 13.3. Queue và consumer

Với message queue:

- Dùng topic/queue riêng theo worker nếu khả thi.
- Hoặc gắn metadata và lọc message theo test run.
- Xác định consumer group.
- Chờ message xử lý hoàn tất bằng điều kiện cụ thể.
- Dọn message thuộc test.
- Kiểm tra dead-letter queue.
- Không purge toàn bộ queue dùng chung.

Một test có thể Pass ở API nhưng background job chưa hoàn thành. Cần phân biệt response đồng bộ với side effect bất đồng bộ và có điều kiện chờ phù hợp.

## 14. Ví dụ thực tế: khôi phục sau test migration

### 14.1. Mục tiêu

Kiểm tra migration database từ schema cũ sang schema mới mà không làm mất dữ liệu.

### 14.2. Baseline ban đầu

- Snapshot database theo schema cũ.
- Bộ dữ liệu đại diện có quan hệ và giá trị biên.
- Phiên bản ứng dụng tương ứng.
- Manifest cấu hình và dependency.
- Kiểm tra số lượng và invariant trước migration.

### 14.3. Thực thi

1. Khôi phục snapshot.
2. Xác minh schema cũ và dữ liệu baseline.
3. Chạy migration.
4. Xác minh schema mới.
5. Kiểm tra dữ liệu, quan hệ, constraint và ứng dụng.
6. Ghi kết quả và log migration.

### 14.4. Khôi phục

Sau khi test:

- Hủy database test hoặc restore snapshot cũ.
- Xác minh schema trở về phiên bản baseline.
- Kiểm tra seed record và invariant.
- Dọn log/artifact tạm theo chính sách.
- Xác nhận không tác động database dùng chung.

Không nên chạy migration thử nghiệm trên database production hoặc database chia sẻ mà không có kế hoạch, quyền và phương án khôi phục đã được phê duyệt.

## 15. Tự động hóa setup và teardown

### 15.1. Setup/teardown trong framework test

Nhiều framework hỗ trợ hook hoặc fixture cho vòng đời test:

- Setup trước từng test.
- Setup một lần trước suite.
- Teardown sau từng test.
- Teardown sau suite.
- Finalizer chạy khi test kết thúc.
- Fixture có scope theo function, class, module hoặc session.

Cần chọn scope phù hợp. Fixture dùng chung ở cấp session có thể tiết kiệm thời gian nhưng tạo rủi ro trạng thái bị thay đổi giữa các test.

### 15.2. Ví dụ pseudocode

~~~text
before_each_test:
    run_id = create_unique_run_id()
    environment = verify_expected_environment()
    resources = create_test_resources(run_id)
    assert_initial_state(resources)

try:
    execute_test_case(resources)
    compare_actual_with_expected()
finally:
    stop_test_jobs(resources)
    cleanup_owned_resources(run_id)
    verify_baseline_or_record_residue()
~~~

Đây là pseudocode để mô tả thứ tự trách nhiệm. API và cú pháp thật phụ thuộc framework và nền tảng của dự án.

### 15.3. Setup và teardown cần idempotent

Một thao tác idempotent có thể được gọi lặp mà không tạo thêm tác động ngoài dự kiến.

Ví dụ:

- Tạo namespace nếu chưa tồn tại.
- Xóa resource đã không còn tồn tại.
- Thu hồi token đã hết hiệu lực.
- Reset một fixture về trạng thái xác định.

Idempotency giúp pipeline có thể retry khi job bị gián đoạn. Tuy nhiên, không được giả định mọi thao tác đều idempotent; gửi email hoặc tạo giao dịch có thể tạo side effect mới khi gọi lại.

### 15.4. Không để cleanup che giấu lỗi test

Nếu test Fail rồi cleanup cũng Fail, phải giữ cả hai kết quả. Không để exception trong teardown ghi đè thông tin failure gốc mà không lưu lại.

Báo cáo nên phân biệt:

- Test outcome.
- Setup outcome.
- Teardown outcome.
- Environment health after run.

## 16. Quản lý môi trường trong CI/CD

### 16.1. Môi trường ephemeral theo pipeline

Mỗi pull request hoặc pipeline có thể tạo một môi trường ngắn hạn:

1. Build artifact.
2. Tạo namespace hoặc stack.
3. Deploy ứng dụng và dependency.
4. Chạy migration và seed.
5. Chạy smoke/integration suite.
6. Thu kết quả và artifact.
7. Dọn môi trường.

Lợi ích là giảm ảnh hưởng giữa các pipeline. Hạn chế là chi phí hạ tầng, thời gian tạo và quản lý resource bị bỏ quên.

### 16.2. Quản lý bằng Infrastructure as Code

Cấu hình hạ tầng dưới dạng mã giúp:

- Version hóa môi trường.
- Review thay đổi cấu hình.
- Tạo lại môi trường nhất quán.
- So sánh giữa staging và pipeline.
- Giảm thao tác thủ công không ghi nhận.

Không phải mọi khác biệt đều có thể loại bỏ. Secret, quota, dữ liệu ngoài và chính sách nhà cung cấp vẫn cần quản lý riêng.

### 16.3. Chính sách hết hạn tài nguyên

Tài nguyên ephemeral nên có:

- Owner.
- Test run ID.
- Thời điểm tạo.
- Thời hạn.
- Nhãn môi trường.
- Trạng thái cleanup.

Một job định kỳ có thể tìm tài nguyên quá hạn thuộc pipeline đã kết thúc và dọn theo allowlist. Cần tránh xóa tài nguyên đang được sử dụng hoặc không xác định được chủ sở hữu.

### 16.4. Lưu bằng chứng sau khi dọn môi trường

Hủy môi trường không có nghĩa xóa hết bằng chứng. Có thể cần giữ:

- Test report.
- Log và trace đã làm sạch dữ liệu nhạy cảm.
- Build ID và manifest.
- Defect ID.
- Setup/teardown report.
- Thông tin baseline fingerprint.
- Danh sách resource còn sót và cách xử lý.

Bằng chứng cần tuân thủ chính sách lưu trữ và quyền truy cập của tổ chức.

## 17. Đo lường chất lượng setup và restore

Một số chỉ báo giúp phát hiện vấn đề về môi trường và cô lập:

- Tỷ lệ setup thành công.
- Thời gian chuẩn bị môi trường.
- Tỷ lệ test bị Blocked do phụ thuộc.
- Tỷ lệ cleanup thành công.
- Số resource tồn dư sau test run.
- Số test flaky do dữ liệu hoặc trạng thái dùng chung.
- Thời gian khôi phục baseline.
- Tỷ lệ test chạy độc lập và song song ổn định.
- Số lần môi trường drift so với manifest.
- Tỷ lệ pipeline phải retry do setup/teardown.

Không nên tối ưu một chỉ số riêng lẻ. Ví dụ giảm thời gian cleanup bằng cách bỏ xác minh có thể khiến resource tồn dư tăng. Cần đánh giá đồng thời tính đúng, độ ổn định, thời gian và chi phí.

## 18. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Bắt đầu test mà không xác minh baseline | Kết quả phụ thuộc trạng thái cũ | Kiểm tra setup và tiền điều kiện |
| Dùng chung tài khoản/dữ liệu có thể thay đổi | Test ảnh hưởng lẫn nhau | Cô lập theo test run hoặc worker |
| Chỉ cleanup khi test Pass | Dữ liệu tồn dư sau Fail | Dùng finally/finalizer và theo dõi teardown |
| Rollback database nhưng quên side effect ngoài | Email, message hoặc giao dịch vẫn tồn tại | Dùng sandbox, outbox và hành động bù |
| Reset toàn bộ môi trường dùng chung | Làm gián đoạn test của nhóm khác | Dùng namespace và allowlist |
| Không ghi build/config | Không tái hiện được kết quả | Lưu manifest và fingerprint |
| Dùng snapshot chứa dữ liệu nhạy cảm không kiểm soát | Rủi ro riêng tư và truy cập | Ẩn danh, phân quyền và giới hạn lưu trữ |
| Cleanup không idempotent | Retry tạo lỗi hoặc xóa sai | Thiết kế thao tác an toàn khi gọi lặp |
| Không xác minh teardown | Môi trường bẩn được dùng tiếp | Có baseline verification |
| Dùng một fixture chung cho test song song | Race condition và flaky | Fixture riêng hoặc dữ liệu chỉ đọc |
| Để background job chạy sau test | Job sửa dữ liệu sau cleanup | Dừng/chờ job và kiểm tra queue |
| Xóa log ngay khi hủy môi trường | Mất bằng chứng điều tra | Lưu artifact cần thiết trước cleanup |

## 19. Bài thực hành: thiết kế setup và restore cho test đặt hàng

### Bối cảnh

Một website bán hàng có luồng đặt hàng:

- Người dùng đăng nhập.
- Thêm sản phẩm vào giỏ.
- Xác nhận địa chỉ.
- Thanh toán qua sandbox.
- Hệ thống tạo đơn và gửi email xác nhận.
- Worker bất đồng bộ cập nhật trạng thái đơn.

Nhóm có một staging dùng chung cho nhiều tester và một pipeline có thể tạo môi trường ephemeral. Một test cần chạy nhiều lần và có thể chạy song song.

### Nhiệm vụ

1. Liệt kê các thành phần của baseline cần xác minh trước khi test.
2. Xác định tài nguyên cần cô lập theo test run.
3. Thiết kế setup cho test thanh toán thành công.
4. Thiết kế teardown nếu test thất bại giữa bước tạo đơn và gửi email.
5. Nêu cách xử lý queue, email và giao dịch sandbox.
6. Xác định bằng chứng để kết luận restore thành công.
7. Chọn cách chạy trên staging dùng chung và pipeline ephemeral; giải thích trade-off.
8. Nêu điều gì cần làm nếu cleanup thất bại.

### Gợi ý phân tích

**1. Baseline**

- Build frontend/backend.
- Schema và migration version.
- Cấu hình sandbox.
- Feature flag.
- Dịch vụ xác thực, database, queue, email sandbox.
- Seed sản phẩm và giá.
- Health endpoint và log.
- Múi giờ, clock và cấu hình mạng.

**2. Tài nguyên cô lập**

- Customer/account riêng.
- Cart và order riêng.
- Correlation ID và test run ID.
- Email recipient/mailbox riêng.
- Queue metadata theo run.
- Payment idempotency key và sandbox transaction reference.
- File hoặc artifact riêng nếu có.

**3. Setup**

- Xác minh đúng môi trường và build.
- Tạo tài khoản và sản phẩm test.
- Xác nhận tồn kho và giỏ trống.
- Xác nhận sandbox sẵn sàng.
- Nạp cấu hình và xác minh health.
- Đăng ký danh sách resource cần cleanup trước khi thực thi.

**4. Teardown khi lỗi giữa chừng**

- Dừng hoặc chờ job test liên quan.
- Kiểm tra đơn và giao dịch đã tạo.
- Dùng API sandbox để hủy/hoàn giao dịch theo chính sách nếu cần.
- Dọn message thuộc test run.
- Xóa đơn/giỏ/tài khoản theo quan hệ và quyền.
- Thu hồi session.
- Xác minh dữ liệu và tài nguyên còn lại.
- Ghi cleanup failure nếu một side effect không thể đảo ngược.

**5. Queue và email**

Dùng correlation ID để tìm message/email của test. Chờ worker xử lý theo điều kiện rõ; không purge queue hoặc inbox dùng chung. Dùng sandbox để tránh gửi email hoặc thu tiền thật.

**6. Bằng chứng restore**

- Baseline fingerprint trước/sau.
- Danh sách resource do run tạo và trạng thái cleanup.
- Không còn message/job thuộc run.
- Tài khoản/session đã xử lý.
- Dữ liệu nền vẫn hợp lệ.
- Health check đạt.
- Log teardown không có lỗi chưa xử lý.

**7. Staging và ephemeral**

Trên staging dùng chung, cần namespace riêng, dữ liệu riêng, lịch chạy và cleanup có kiểm soát. Trên ephemeral, có thể tạo môi trường riêng cho run và hủy toàn bộ sau khi lưu bằng chứng. Nếu test phụ thuộc cấu hình staging thực tế, vẫn cần một số kiểm tra tích hợp trên staging theo kế hoạch.

**8. Cleanup thất bại**

Đánh dấu môi trường chưa sạch, lưu resource ID và lỗi, ngăn test tiếp theo sử dụng trạng thái bị ảnh hưởng, rồi chạy quy trình cleanup có kiểm soát hoặc tạo môi trường mới. Không xóa rộng để xử lý nhanh.

## 20. Tự kiểm tra kiến thức

**Câu 1.** Baseline môi trường là gì?

**Đáp án:** Là cấu hình và trạng thái chuẩn được xác định cho môi trường hoặc test run, gồm phiên bản, cấu hình, schema, dịch vụ phụ thuộc, dữ liệu nền và các điều kiện liên quan.

**Câu 2.** Trạng thái ban đầu có phải luôn giống nhau cho mọi test không?

**Đáp án:** Không. Baseline môi trường có thể chung, nhưng mỗi test có tiền điều kiện và dữ liệu riêng theo mục tiêu.

**Câu 3.** Cleanup khác restore thế nào?

**Đáp án:** Cleanup chủ yếu dọn tài nguyên do test tạo; restore rộng hơn, đưa môi trường hoặc tài nguyên về baseline, có thể gồm khôi phục snapshot, cấu hình, queue, cache và service.

**Câu 4.** Vì sao teardown cần chạy cả khi test Fail?

**Đáp án:** Vì test có thể đã tạo dữ liệu hoặc side effect trước khi thất bại. Nếu không dọn, trạng thái tồn dư sẽ ảnh hưởng lần chạy sau.

**Câu 5.** Rollback database có hoàn tác email đã gửi không?

**Đáp án:** Không. Side effect ngoài transaction như email, message hoặc giao dịch sandbox cần cơ chế riêng, ví dụ sandbox, cleanup hoặc hành động bù.

**Câu 6.** Có nên reset toàn bộ database staging sau mỗi test không?

**Đáp án:** Không nếu staging được chia sẻ hoặc có test khác đang sử dụng. Nên cô lập theo namespace/owner hoặc dùng môi trường riêng.

**Câu 7.** Làm sao biết restore đã thành công?

**Đáp án:** Cần xác minh resource test đã dọn, baseline data và cấu hình đúng, service health đạt, queue/cache/session được xử lý và không còn lỗi cleanup chưa giải quyết.

**Câu 8.** Nếu test Pass nhưng teardown Fail thì báo cáo thế nào?

**Đáp án:** Ghi riêng test outcome là Pass và teardown outcome là Fail; môi trường chưa được xác nhận sạch, cần xử lý trước khi dùng cho lần chạy tiếp theo.

## 21. Tổng kết

Thiết lập trạng thái ban đầu và khôi phục sau khi thực hiện là hai phần quan trọng của một vòng kiểm thử ổn định:

- **Setup** chuẩn bị build, cấu hình, database, dịch vụ phụ thuộc, tài khoản, dữ liệu và tiền điều kiện.
- **Baseline** mô tả điểm xuất phát có thể nhận diện và tái lập.
- **Isolation** ngăn test hoặc worker làm nhiễm trạng thái của nhau ở database, cache, session, queue, file và tài nguyên ngoài.
- **Teardown** dọn tài nguyên do test tạo và cần chạy cả khi test thất bại.
- **Cleanup** dọn dữ liệu/tài nguyên; **restore** đưa môi trường về baseline; rollback, snapshot, reset API, tái tạo môi trường và hành động bù là những chiến lược khác nhau.
- Reset cần giới hạn đúng môi trường, namespace và quyền; không thực hiện thao tác phá hủy rộng trên môi trường dùng chung.
- Khôi phục phải được xác minh bằng bằng chứng về dữ liệu, cấu hình, service health và tài nguyên tồn dư.
- Kết quả test, setup và teardown cần được báo cáo riêng để không che giấu môi trường chưa sạch.

**Nguyên tắc thực hành:** trước khi chạy, hãy chứng minh môi trường ở đúng trạng thái; sau khi chạy, hãy chứng minh các thay đổi đã được dọn hoặc khôi phục theo kế hoạch. Một test chỉ thực sự có thể lặp lại khi cả điểm bắt đầu lẫn cách kết thúc đều được kiểm soát.
