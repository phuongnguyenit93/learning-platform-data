# Nhóm các ca theo mục tiêu, phạm vi hoặc đặc tính

> **Mục tiêu học tập:** Sau bài này, người học có thể (1) giải thích vì sao cần tổ chức test case thành các nhóm có mục đích rõ; (2) phân biệt test case, test suite, test set và test run; (3) chọn trục nhóm theo mục tiêu kiểm thử, phạm vi chức năng hoặc đặc tính của ca; (4) thiết kế cấu trúc suite phân cấp và metadata/tag có quy ước; (5) xác định thứ tự, phụ thuộc, dữ liệu và điều kiện thực thi; (6) chọn tập test phù hợp cho thay đổi, sprint hoặc release dựa trên rủi ro; (7) đánh giá độ bao phủ của suite và tránh các chỉ số gây hiểu nhầm; và (8) bảo trì bộ kiểm thử để giảm trùng lặp, flaky test và chi phí thực thi.

Bài thuộc chương **Ca kiểm thử và bộ kiểm** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Mô-đun xây dựng nền tảng kiểm thử phần mềm từ phân biệt *error – defect – failure*, *verification – validation*, cấp độ và loại kiểm thử đến thiết kế test case, chuẩn bị dữ liệu/môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào cách biến một tập ca kiểm thử rời rạc thành các nhóm có thể tìm, chọn, thực thi và bảo trì: **nhóm theo mục tiêu, phạm vi hoặc đặc tính để mỗi lần chạy có đúng bằng chứng cần thiết cho quyết định đang được đưa ra.**

## 1. Vì sao cần nhóm các ca kiểm thử?

Một nhóm sản phẩm có thể sở hữu hàng trăm hoặc hàng nghìn test case. Nếu tất cả nằm trong một danh sách dài, nhóm khó trả lời những câu hỏi thực tế:

- Trước khi merge một thay đổi nhỏ, cần chạy những test nào?
- Trước release, hành trình quan trọng nào phải được kiểm tra?
- Những test nào xác minh riêng chức năng đăng nhập?
- Test nào liên quan đến dữ liệu cá nhân hoặc thanh toán?
- Những test nào chạy tự động trong CI, test nào cần môi trường đặc biệt?
- Test nào chậm, không ổn định hoặc phụ thuộc đối tác?
- Nếu một test fail, ai hiểu phạm vi ảnh hưởng và cần kiểm tra thêm ở đâu?

Nhóm test case giúp tổ chức câu trả lời. Một suite tốt cho biết **vì sao các ca được đặt cùng nhau, khi nào nên chạy, điều kiện cần có và kết quả được dùng để quyết định điều gì**.

Ví dụ, một hệ thống đặt lịch có thể có các ca kiểm thử cho đăng nhập, tìm bác sĩ, xem khung giờ, đặt lịch, thanh toán, hủy lịch và gửi thông báo. Nhóm có thể tạo:
- suite smoke để xác nhận các hành trình cốt lõi còn hoạt động sau deploy;
- suite đặt lịch để kiểm tra toàn bộ quy tắc của chức năng booking;
- suite bảo mật để kiểm tra xác thực, phân quyền và dữ liệu nhạy cảm;
- suite hồi quy trước release để chọn các ca có liên quan tới thay đổi và rủi ro;
- suite hiệu năng để đo tải và thời gian xử lý.

Một ca kiểm thử có thể xuất hiện trong nhiều nhóm logic. Ca xác nhận người dùng không thể xem lịch của người khác vừa thuộc phạm vi đặt lịch, vừa thuộc nhóm bảo mật, vừa có thể được chọn vào regression suite khi thay đổi authorization. Không cần sao chép nội dung ca kiểm thử thành ba bản khác nhau.

### 1.1. Lợi ích của việc nhóm đúng

1. **Chọn đúng phạm vi:** chạy phần cần thiết theo mục tiêu và rủi ro.
2. **Giảm thời gian phản hồi:** smoke hoặc sanity suite có thể chạy sớm trước khi chạy hồi quy rộng.
3. **Tăng khả năng truy vết:** liên kết test với yêu cầu, tính năng, rủi ro và thay đổi.
4. **Làm rõ quyền sở hữu:** mỗi nhóm có owner, môi trường, dữ liệu và quy tắc bảo trì.
5. **Báo cáo có ý nghĩa:** biết vùng nào đã được kiểm, chưa kiểm hoặc bị chặn.
6. **Hỗ trợ tự động hóa:** lựa chọn test theo tag, tầng, thời gian hoặc điều kiện môi trường.
7. **Giảm lặp và bỏ sót:** phát hiện các ca trùng nội dung hoặc rủi ro chưa có test.

Nhóm nhiều không đồng nghĩa tổ chức tốt. Nếu suite được tạo tùy tiện, có tên không rõ, chứa nhiều ca không liên quan hoặc không ai bảo trì, nó làm tăng độ phức tạp thay vì giảm.

## 2. Phân biệt test case, test suite, test set và test run

Các thuật ngữ có thể khác nhau giữa công cụ hoặc tổ chức. Nhóm cần thống nhất cách dùng trong dự án.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Test case – ca kiểm thử** | Mô tả một điều kiện/hành vi cần kiểm, gồm tiền điều kiện, dữ liệu, bước và expected result | Người dùng không có quyền không thể xem lịch của người khác |
| **Test suite – bộ kiểm thử** | Nhóm có tên và mục đích rõ, chứa các test case được tổ chức để quản lý hoặc thực thi | Suite kiểm tra phân quyền lịch hẹn |
| **Test set – tập kiểm thử** | Một lựa chọn cụ thể các test case cho một phạm vi hoặc mục tiêu nhất định; có thể được tạo từ nhiều suite | Tập test chọn cho release 2.4 |
| **Test run – lượt chạy** | Một lần thực thi test set/suite trên build, môi trường và dữ liệu cụ thể, có kết quả thực tế | Regression run trên build 2.4.0-rc3 ở staging |

Một test case là đơn vị mô tả hành vi cần kiểm. Suite là cách tổ chức và tái sử dụng các ca. Test set là lựa chọn được áp dụng cho một nhiệm vụ. Test run ghi nhận điều gì đã thực sự được thực hiện trong điều kiện cụ thể.

Ví dụ:
- Suite "Smoke – Web" là nhóm được duy trì lâu dài.
- Trước một lần triển khai, nhóm chọn một số ca từ "Smoke – Web", "Payment" và "Authentication" thành test set "Pre-deploy 2.4".
- Khi chạy test set trên build cụ thể ở staging, kết quả được ghi thành test run.

### 2.1. Không đồng nhất suite với một lần chạy

Tên suite không chứng minh suite đã chạy. Một báo cáo cần ghi:
- suite/test set nào được chọn;
- phiên bản test case;
- build hoặc commit được kiểm;
- môi trường và dữ liệu;
- thời gian chạy;
- ca nào pass, fail, blocked, skipped hoặc not run;
- defect và bằng chứng liên quan.

Nếu suite được cập nhật giữa hai lần chạy, cần biết phiên bản nào đã tạo ra kết quả. Nếu không, so sánh giữa các build có thể sai vì tập test khác nhau.

## 3. Ba trục nhóm chính: mục tiêu, phạm vi và đặc tính

Đề bài nhóm test case theo ba góc nhìn. Chúng bổ sung nhau và không nhất thiết phải là ba cây thư mục tách biệt.

| Trục nhóm | Câu hỏi cần trả lời |
|---|---|
| **Mục tiêu** | Chạy để xác nhận điều gì hoặc hỗ trợ quyết định nào? |
| **Phạm vi** | Đang kiểm tra tính năng, thành phần hay hành trình nào? |
| **Đặc tính** | Các ca có chung tầng, loại, rủi ro, dữ liệu hoặc cách thực thi nào? |

Một test case có thể được phân loại đồng thời theo cả ba trục. Ví dụ:
- Mục tiêu: regression.
- Phạm vi: checkout.
- Đặc tính: API integration, high risk, automated, medium duration.

Việc nhóm theo nhiều chiều giúp chọn test linh hoạt hơn so với đặt mỗi ca trong đúng một thư mục cố định.

## 4. Nhóm theo mục tiêu kiểm thử

Trục mục tiêu trả lời: **nhóm muốn chứng minh điều gì sau khi chạy các ca này?**

### 4.1. Smoke suite

Smoke suite kiểm tra nhanh những đường đi thiết yếu để xác nhận build hoặc môi trường đủ ổn định cho các bước kiểm thử tiếp theo.

Ví dụ:
- Ứng dụng khởi động và health endpoint hoạt động.
- Người dùng thử có thể đăng nhập.
- Danh sách lịch hẹn tải được.
- Một lịch thử có thể được tạo trong sandbox.
- Dịch vụ gửi thông báo có thể tiếp nhận yêu cầu thử.

Smoke suite nên nhỏ, nhanh, ổn định và bao phủ các điểm sống còn. Nó không chứng minh toàn bộ chức năng hoặc mọi trường hợp biên.

### 4.2. Sanity suite

Sanity suite tập trung xác nhận nhanh một thay đổi hoặc vùng vừa được sửa có hoạt động hợp lý trước khi đầu tư chạy hồi quy rộng.

Ví dụ sau khi sửa bộ lọc lịch:
- lọc theo ngày;
- lọc theo bác sĩ;
- xóa bộ lọc;
- kết quả không bị rỗng sai khi có dữ liệu.

Smoke thường trả lời "build có đủ khỏe để kiểm tiếp không?", còn sanity trả lời "thay đổi cụ thể có hoạt động cơ bản như mong đợi không?". Cách dùng tên có thể khác giữa đội; hãy định nghĩa trong quy ước dự án.

### 4.3. Regression suite

Regression suite chứa các ca được chọn để phát hiện hành vi hiện có bị ảnh hưởng bởi thay đổi mới.

Có thể tổ chức:
- regression toàn hệ thống;
- regression theo tính năng;
- regression theo dependency;
- regression theo rủi ro;
- regression tối thiểu cho mỗi pull request;
- regression rộng trước release.

Không nên mặc định mọi test case trong kho đều thuộc regression suite. Cần ưu tiên những hành vi có khả năng bị ảnh hưởng và hậu quả đáng kể nếu sai.

### 4.4. Acceptance hoặc business validation suite

Nhóm này kiểm tra tiêu chí chấp nhận và kết quả nghiệp vụ mà stakeholder quan tâm.

Ví dụ:
- khách đủ điều kiện đặt lịch;
- lịch không thể đặt vào khung giờ đã kín;
- phí hủy được tính đúng theo chính sách;
- trạng thái thanh toán phản ánh kết quả provider;
- người dùng nhận được xác nhận đúng nội dung.

Expected result phải được xác nhận từ test basis có thẩm quyền. Suite acceptance không nên chỉ kiểm tra HTTP status hoặc chi tiết nội bộ không đại diện giá trị nghiệp vụ.

### 4.5. Release readiness suite

Release readiness suite hỗ trợ quyết định có đủ bằng chứng để phát hành hay chưa. Nó có thể kết hợp các ca:
- smoke và luồng trọng yếu;
- regression theo thay đổi;
- security và permission;
- migration/data integrity;
- performance hoặc reliability theo rủi ro;
- backup/restore và operational checks;
- acceptance/UAT.

Đây không nhất thiết là một loại test riêng. Nó là một tập được chọn từ nhiều suite và nhiều tầng để hỗ trợ quyết định release.

### 4.6. Exploratory charter hoặc nhóm phiên khám phá

Một số hoạt động kiểm thử khám phá được tổ chức theo mục tiêu hoặc charter thay vì test case từng bước cố định.

Ví dụ charter:
- khám phá hành vi khi người dùng đổi múi giờ trong lúc đặt lịch;
- tìm cách tạo lịch trùng bằng nhiều tab;
- khám phá trạng thái không xác định khi provider phản hồi chậm.

Kết quả có thể tạo test case mới, defect hoặc hiểu biết bổ sung. Không nên ép mọi hoạt động khám phá thành script tuyến tính nếu mục tiêu là học về sản phẩm.

## 5. Nhóm theo phạm vi chức năng hoặc thành phần

Trục phạm vi trả lời: **ca kiểm thử thuộc vùng sản phẩm nào?**

### 5.1. Theo tính năng hoặc miền nghiệp vụ

Ví dụ hệ thống đặt lịch:
- Authentication và account.
- Doctor directory.
- Availability/search.
- Booking.
- Payment.
- Cancellation/refund.
- Notification.
- Reporting.

Cách nhóm này giúp owner tính năng tìm và bảo trì các ca liên quan. Nó cũng hỗ trợ phân tích ảnh hưởng khi một module thay đổi.

### 5.2. Theo hành trình người dùng

Một hành trình có thể đi qua nhiều module:
- đăng nhập;
- tìm bác sĩ;
- chọn khung giờ;
- xác nhận thông tin;
- thanh toán;
- nhận thông báo.

Nhóm theo hành trình giúp kiểm tra tương tác xuyên thành phần và giá trị đầu-cuối. Một suite "Book appointment end-to-end" có thể chứa một số ca happy path, negative path và trạng thái đặc biệt.

Không nên chỉ dựa vào E2E cho mọi quy tắc. Những logic nhỏ có thể kiểm tra nhanh và ổn định hơn ở unit, component hoặc API layer.

### 5.3. Theo thành phần kỹ thuật hoặc ranh giới tích hợp

Ví dụ:
- API gateway;
- booking service;
- payment adapter;
- database repository;
- notification worker;
- message broker;
- external provider integration.

Nhóm này hữu ích cho developer, tester và vận hành khi cần khoanh vùng một thành phần hoặc contract. Cần tránh tổ chức suite theo tên lớp/hàm quá nhỏ nếu nó khiến test khó sống cùng thay đổi kiến trúc.

### 5.4. Theo dữ liệu hoặc đối tượng nghiệp vụ

Có thể nhóm theo:
- account và role;
- lịch hẹn;
- slot;
- coupon;
- payment/refund;
- tenant;
- loại hồ sơ hoặc trạng thái.

Cách nhóm này hữu ích khi dữ liệu có quy tắc đặc thù. Ví dụ các ca liên quan trạng thái "pending" có thể kiểm tính chuyển trạng thái, timeout, retry và đối soát.

### 5.5. Theo phạm vi không gian hoặc cấu hình triển khai

Với hệ thống đa tenant, đa region hoặc đa nền tảng, có thể nhóm theo:
- tenant hoặc phân vùng dữ liệu;
- region;
- browser/device;
- locale/timezone;
- phiên bản client/server;
- môi trường tích hợp.

Không nên tạo một suite riêng cho mọi tổ hợp nếu tổ hợp có thể biểu diễn bằng tham số hoặc tag. Chọn các tổ hợp có ý nghĩa theo ma trận tương thích và rủi ro.

## 6. Nhóm theo đặc tính của ca kiểm thử

Trục đặc tính trả lời: **các ca có điểm chung nào về phương pháp, tầng, rủi ro, dữ liệu hoặc điều kiện thực thi?**

### 6.1. Theo cấp độ kiểm thử

- Unit test.
- Component test.
- Integration test.
- System test.
- Acceptance test.

Nhóm theo cấp độ giúp biết phạm vi phụ thuộc và chi phí thực thi. Unit suite thường nhanh và cô lập; integration suite cần nhiều thành phần; system/E2E suite thường cần môi trường gần thực tế hơn.

Một ca test thuộc cấp độ nào phụ thuộc đối tượng và ranh giới đang kiểm, không chỉ công cụ sử dụng. Test API có thể là component test nếu kiểm một service cô lập, hoặc integration test nếu xác minh giao tiếp giữa nhiều thành phần.

### 6.2. Theo loại hoặc thuộc tính chất lượng

Ví dụ:
- Functional.
- Security.
- Performance.
- Reliability/recovery.
- Usability/accessibility.
- Compatibility.
- Localization.
- Data integrity.

Một suite security có thể chứa test API, UI và integration; một suite performance có thể tập trung API hoặc toàn hành trình. Đừng đồng nhất "test level" với "test type": cấp độ mô tả phạm vi đối tượng, còn loại mô tả mục tiêu/thuộc tính được đánh giá.

### 6.3. Theo rủi ro và mức ưu tiên

Có thể gắn:
- critical/high/medium/low;
- risk area;
- business impact;
- likelihood;
- detectability;
- regulatory/security requirement;
- release blocker.

Ví dụ:
- ngăn truy cập lịch của người khác: high;
- định dạng một nhãn phụ ít dùng: low;
- không tạo giao dịch thanh toán trùng: critical.

Mức rủi ro cần dựa trên đánh giá của nhóm và chủ sở hữu nghiệp vụ, không chỉ do người viết test tự gán. Khi rủi ro thay đổi, tag và lựa chọn suite cần được xem lại.

### 6.4. Theo cách thực thi

- Automated.
- Manual.
- Exploratory.
- API-driven.
- Browser/UI.
- Device-specific.
- Requires external sandbox.
- Requires human approval.

Một ca manual không có nghĩa nó kém quan trọng; có những tiêu chí usability hoặc exploratory cần con người. Một ca automated không có nghĩa kết quả luôn đáng tin; cần quản lý flaky và test data.

### 6.5. Theo chi phí và thời gian chạy

Có thể dùng các nhóm:
- fast: vài giây hoặc dưới một phút;
- medium: vài phút;
- slow: thời gian dài hoặc phụ thuộc môi trường;
- expensive: cần hạ tầng, dữ liệu lớn hoặc dịch vụ ngoài.

Ngưỡng thời gian nên do nhóm thống nhất theo pipeline thực tế. Tag duration giúp lập kế hoạch nhưng không nên dùng làm lý do loại bỏ test rủi ro cao khỏi release readiness.

### 6.6. Theo trạng thái ổn định và điều kiện

- Stable.
- Flaky/quarantined.
- Requires seeded data.
- Requires isolated environment.
- Requires external provider.
- Requires feature flag.
- Known limitation.

Không nên để trạng thái flaky tồn tại vô thời hạn. Tag quarantine phải đi cùng owner, lý do, ngày xem lại và đánh giá rủi ro. Nếu test có thể phát hiện lỗi nghiêm trọng, cần phương án kiểm tra thay thế trong thời gian quarantine.

## 7. Kết hợp nhiều trục bằng metadata và tag

Nếu một test case chỉ được đặt trong một thư mục, nhóm có thể phải chọn giữa nhiều cách tổ chức hợp lý. Metadata và tag cho phép một ca thuộc nhiều góc nhìn mà không nhân bản nội dung.

### 7.1. Metadata gợi ý cho một test case

| Trường | Mục đích | Ví dụ |
|---|---|---|
| ID | Định danh ổn định | BOOK-AUTH-014 |
| Title | Mô tả hành vi ngắn gọn | Người dùng không thể xem lịch của tài khoản khác |
| Objective | Mục tiêu kiểm | Xác minh authorization theo owner |
| Feature/scope | Vùng sản phẩm | Booking / Appointment detail |
| Test level | Cấp độ | API integration |
| Test type | Thuộc tính | Functional, Security |
| Risk | Mức rủi ro | High |
| Priority | Thứ tự ưu tiên | P1 |
| Automation | Cách thực thi | Automated |
| Duration | Chi phí dự kiến | Fast |
| Environment | Điều kiện chạy | Test API environment |
| Data requirement | Dữ liệu cần | Hai account, một lịch thuộc account B |
| Preconditions | Tiền điều kiện | Token A hợp lệ, lịch B tồn tại |
| Dependencies | Phụ thuộc | Identity service, booking API |
| Requirement links | Truy vết | REQ-AUTH-08 |
| Owner | Người/nhóm bảo trì | Booking QA |
| Status | Trạng thái test | Active |
| Last reviewed | Lần review gần nhất | Ngày/version theo công cụ |

Không phải mọi dự án cần tất cả trường. Chọn metadata đủ để tìm, chọn, thực thi, giải thích và bảo trì test. Trường không được sử dụng hoặc không có owner cập nhật sẽ trở thành gánh nặng.

### 7.2. Tag nên có từ vựng được quản lý

Ví dụ bộ tag:
- purpose: smoke, sanity, regression, acceptance;
- scope: auth, booking, payment, notification;
- level: unit, component, integration, system, acceptance;
- type: functional, security, performance, accessibility;
- risk: critical, high, medium, low;
- execution: automated, manual, exploratory;
- duration: fast, medium, slow;
- environment: api-test, browser, sandbox;
- state: active, quarantine, deprecated.

Tên tag phải thống nhất cách viết, số ít/số nhiều và quy tắc phân loại. Nếu có hai tag gần giống như payment và payments, bộ lọc có thể bỏ sót ca.

### 7.3. Ví dụ một ca có nhiều chiều

~~~yaml
id: BOOK-AUTH-014
title: Người dùng không thể xem lịch của tài khoản khác
objective:
  - Xác minh kiểm soát quyền sở hữu lịch
scope:
  - booking
  - appointment-detail
level:
  - integration
type:
  - functional
  - security
risk: high
priority: P1
execution: automated
duration: fast
environment:
  - api-test
data:
  - account-a
  - account-b
  - appointment-owned-by-b
requirements:
  - REQ-AUTH-08
owner: booking-qa
status: active
~~~

Đây là ví dụ metadata minh họa. Cấu trúc thực tế phụ thuộc test management tool hoặc repository của nhóm. Điều quan trọng là cùng một ca có thể được truy vấn vào:
- suite smoke nếu được chọn làm kiểm tra nhanh;
- suite booking theo phạm vi;
- suite security theo thuộc tính;
- regression suite khi thay đổi authorization.

### 7.4. Tag không thay thế mô tả test case

Tag giúp lọc nhưng không nói đủ:
- tại sao test tồn tại;
- dữ liệu cụ thể;
- expected result;
- cách thu bằng chứng;
- vì sao rủi ro cao;
- điều kiện nào khiến test cần sửa.

Một test case vẫn phải tự hiểu được và truy vết được.

## 8. Thiết kế cấu trúc suite phân cấp

Một cấu trúc suite có thể gồm các tầng từ mục tiêu rộng tới vùng cụ thể. Không nhất thiết phải phản chiếu nguyên xi cấu trúc source code.

Ví dụ:

~~~text
Testing Catalog
├── Pre-merge
│   ├── Smoke
│   ├── Fast regression
│   └── Contract checks
├── Release readiness
│   ├── Critical user journeys
│   ├── High-risk regression
│   ├── Security checks
│   └── Data migration checks
├── Product scope
│   ├── Authentication
│   ├── Booking
│   ├── Payment
│   └── Notification
├── Quality characteristics
│   ├── Performance
│   ├── Reliability
│   ├── Accessibility
│   └── Compatibility
└── Exploratory charters
    ├── Timezone and calendar
    └── Concurrent booking
~~~

Cấu trúc trên là một cách nhìn danh mục, không phải bắt buộc phải tạo cây thư mục đúng như vậy. Một công cụ có thể lưu test case một lần và tạo các suite ảo bằng truy vấn tag.

### 8.1. Chọn cấu trúc theo cách nhóm sử dụng

Hãy hỏi:
- Ai là người tìm suite?
- Họ tìm theo tính năng, mục tiêu, rủi ro hay môi trường?
- Suite được chạy tự động hay chọn thủ công?
- Có cần ownership theo team?
- Có nhiều dự án hoặc sản phẩm dùng chung test không?
- Cấu trúc có thay đổi nhiều khi kiến trúc đổi không?

Nếu nhóm thường chọn test theo mục tiêu release, đặt suite mục tiêu ở mức dễ truy cập. Nếu owner tính năng cần quản lý test riêng, có thể thêm view theo feature. Đừng tạo quá nhiều tầng khiến người dùng phải nhớ đường dẫn sâu.

### 8.2. Suite tĩnh và suite động

- **Suite tĩnh:** danh sách test case được chọn và lưu cố định. Phù hợp với tập kiểm soát chặt, cần review hoặc yêu cầu audit.
- **Suite động:** tập được tạo từ query/filter, ví dụ tất cả ca có tag risk=high và status=active. Phù hợp với danh mục lớn và nhiều chiều phân loại.

Suite động cần kiểm soát truy vấn. Nếu tag thay đổi, số ca trong suite có thể đổi mà người quản lý không nhận ra. Với release gate, nên lưu snapshot danh sách test thực tế đã chọn.

### 8.3. Tránh cấu trúc quá sâu hoặc quá rộng

- Suite quá rộng: khó hiểu mục tiêu, kết quả fail khó khoanh vùng.
- Suite quá nhỏ: quá nhiều nhóm vụn, khó quản lý.
- Cây quá sâu: khó tìm và dễ phụ thuộc cấu trúc folder.
- Cây theo source code: refactor kiến trúc làm suite đổi theo, dù mục tiêu nghiệp vụ không đổi.
- Suite trùng lặp: cùng ca được copy thành nhiều bản, expected lệch nhau theo thời gian.

Chọn số tầng vừa đủ và cho phép metadata xử lý các chiều cắt ngang.

## 9. Xác định thứ tự chạy và quan hệ phụ thuộc

Một bộ test có thể chạy theo nhiều chiến lược. Thứ tự nên phản ánh mục tiêu và dependency thực, không phải thói quen tình cờ.

### 9.1. Nguyên tắc ưu tiên

Một thứ tự tham khảo:
1. Kiểm tra cấu hình, build và môi trường.
2. Smoke test nhanh.
3. Test nhanh theo vùng thay đổi.
4. Contract/component/integration test.
5. Regression theo rủi ro và hành trình quan trọng.
6. Test chậm hoặc cần tài nguyên đặc biệt.
7. Exploratory, usability hoặc kiểm tra thủ công có chủ đích.

Thứ tự này không cố định. Ví dụ một migration cần kiểm tra backup/restore trước khi chạy test có thể thay đổi dữ liệu; một test security có thể phải chạy sớm theo policy.

### 9.2. Test độc lập và test phụ thuộc

Ưu tiên thiết kế test độc lập:
- tự tạo dữ liệu cần thiết;
- không dựa vào test trước để tạo state;
- cleanup hoặc cô lập dữ liệu;
- có thể chạy riêng;
- có thể chạy song song nếu tài nguyên cho phép.

Nếu test B chỉ chạy được sau test A vì A tạo tài khoản, việc fail của A có thể chặn B và khiến kết quả khó hiểu. Tốt hơn là B tự chuẩn bị tài khoản hoặc dùng fixture được quản lý rõ.

Một số workflow end-to-end cố ý kiểm tra chuỗi hành động. Khi đó dependency là một phần của scenario, cần ghi rõ trong test case và không để các test độc lập khác phụ thuộc vào state của workflow.

### 9.3. Quản lý dependency graph

Có thể biểu diễn quan hệ:

~~~mermaid
flowchart TD
  A["Environment ready"] --> B["Authentication smoke"]
  B --> C["Booking API smoke"]
  C --> D["Booking integration"]
  D --> E["Payment journey"]
  D --> F["Cancellation journey"]
  E --> G["Release readiness decision"]
  F --> G
~~~

Nếu một test phụ thuộc môi trường hoặc dịch vụ ngoài, ghi rõ:
- dependency;
- cách xác minh readiness;
- timeout;
- cách phân biệt lỗi môi trường và lỗi sản phẩm;
- cách xử lý khi blocked.

Không nên dùng thứ tự chạy để che giấu dependency dữ liệu. Hãy làm dependency tường minh hoặc thiết kế lại để test độc lập hơn.

### 9.4. Chạy song song

Chạy song song rút ngắn thời gian nhưng có thể gây:
- tranh chấp dữ liệu;
- lock;
- rate limit;
- resource contention;
- xung đột tài khoản;
- test cleanup xóa dữ liệu của test khác.

Trước khi parallelize:
- kiểm tra test isolation;
- tạo namespace/dataset riêng;
- giới hạn concurrency;
- tránh chia sẻ tài khoản hoặc record có thể sửa;
- xác định dependency không thể song song;
- theo dõi flakiness và tải môi trường.

## 10. Chọn test set cho từng tình huống

Suite là danh mục có thể tái sử dụng. Test set là lựa chọn cụ thể cho một mục tiêu hoặc thay đổi.

### 10.1. Khi có pull request nhỏ

Có thể chọn:
- lint/type/build;
- unit/component test liên quan;
- contract test của module;
- smoke nhanh nếu thay đổi ảnh hưởng startup hoặc routing;
- regression theo file/module và dependency;
- security scan theo policy.

Không nên chỉ dựa vào tên file thay đổi. Một thay đổi config hoặc shared library có thể tác động rộng hơn vị trí code.

### 10.2. Khi sửa defect

Chọn:
- confirmation test tái hiện defect cũ;
- regression cho nhánh logic và hành trình liên quan;
- test negative/boundary gần điều kiện gây lỗi;
- test tích hợp nếu defect nằm ở ranh giới;
- test dữ liệu/side effect nếu có thay đổi state.

### 10.3. Khi nâng cấp dependency hoặc môi trường

Chọn:
- startup/smoke;
- compatibility và contract;
- test các module dùng dependency;
- regression theo impact map;
- performance/reliability/security khi thay đổi có thể ảnh hưởng các thuộc tính đó;
- migration và rollback test nếu dữ liệu hoặc schema thay đổi.

### 10.4. Trước release

Chọn test set theo:
- mục tiêu release;
- các thay đổi đã tích hợp;
- rủi ro trọng yếu;
- yêu cầu bắt buộc;
- test bị blocked/not run;
- môi trường và dữ liệu;
- năng lực và thời gian còn lại.

Nếu phải cắt phạm vi vì thời gian, người có thẩm quyền cần biết rõ rủi ro nào chưa có bằng chứng và chấp nhận bằng quyết định minh bạch.

### 10.5. Ví dụ ma trận chọn test

| Tình huống | Nhóm ưu tiên | Nhóm bổ sung |
|---|---|---|
| Thay đổi UI label | UI smoke, accessibility/content check liên quan | Cross-browser nếu vùng bị ảnh hưởng |
| Thay đổi quyền truy cập | Authorization, negative security, regression theo role | Audit/logging, tenant isolation |
| Sửa logic tính phí | Confirmation, boundary, calculation regression | Payment integration, data integrity |
| Nâng database driver | Smoke, CRUD, transaction, targeted regression | Performance, soak, backup/restore |
| Thay đổi queue worker | Contract/message, retry, duplicate handling | Load, backlog recovery, long-running |
| Phát hành lớn | Release readiness, critical journey, high-risk regression | Security, performance, migration, UAT |

Đây là hướng chọn ban đầu. Nhóm phải điều chỉnh theo impact analysis và kiến trúc thực tế.

## 11. Đánh giá độ bao phủ của suite

Có nhiều cách nói "coverage". Cần nêu rõ đang đo bao phủ điều gì.

### 11.1. Requirement coverage

Tỷ lệ yêu cầu hoặc acceptance criteria có ít nhất một test liên kết. Tuy nhiên một yêu cầu có thể cần nhiều test cho positive, negative, boundary và role.

### 11.2. Feature/scope coverage

Các chức năng, module hoặc hành trình trọng yếu đã có test và đã được thực thi. Cần phân biệt:
- đã có test;
- đã chạy;
- chạy đạt;
- chạy nhưng blocked;
- chưa có test.

### 11.3. Risk coverage

Mức độ rủi ro đã được kiểm bằng bằng chứng phù hợp. Có thể gắn mỗi risk với:
- test case;
- suite;
- mức ưu tiên;
- kết quả gần nhất;
- bằng chứng;
- rủi ro còn lại.

Một risk có thể cần nhiều tầng test; một test có thể hỗ trợ nhiều risk. Không nên coi số test case bằng số rủi ro được bao phủ.

### 11.4. Test execution coverage

Có thể báo cáo số ca trong test set theo trạng thái:
- pass;
- fail;
- blocked;
- skipped;
- not run.

Ví dụ có 100 ca được chọn, 85 pass, 5 fail, 5 blocked và 5 not run. Không nên nói "85% coverage" nếu không giải thích đó là tỷ lệ pass trên test set, không phải coverage yêu cầu hay rủi ro.

### 11.5. Coverage không chứng minh chất lượng oracle

Một requirement có thể được liên kết với test nhưng expected sai. Một test có thể chạy pass mà assertion yếu. Do đó cần review:
- test basis;
- expected result;
- dữ liệu và tiền điều kiện;
- phạm vi assertion;
- chất lượng bằng chứng;
- rủi ro không được test.

## 12. Tránh trùng lặp và quản lý test case dùng chung

Một ca có thể được đưa vào nhiều suite. Có hai cách triển khai:
- cùng một test case ID được tham chiếu từ nhiều suite;
- sao chép test case thành nhiều bản.

Thông thường, tham chiếu cùng một ID giúp tránh lệch expected và giảm chi phí bảo trì. Chỉ tách thành ca riêng khi mục tiêu, dữ liệu, tiền điều kiện hoặc expected thực sự khác.

### 12.1. Dấu hiệu trùng lặp

- Tiêu đề khác nhưng bước và expected giống nhau.
- Cùng một quy tắc được kiểm ở nhiều test mà không có mục tiêu riêng.
- Một ca được copy để đưa vào suite khác.
- Các bản sao được sửa không đồng thời.
- Nhiều test chỉ khác dữ liệu nhưng không có tham số hóa.

### 12.2. Khi nào nên tách test case?

Tách khi:
- có mục tiêu độc lập;
- expected khác nhau;
- tiền điều kiện hoặc quyền khác nhau;
- cần báo cáo riêng theo rủi ro;
- lỗi có thể xảy ra độc lập và cần chẩn đoán riêng.

Có thể giữ một test case tham số hóa khi cùng logic, cùng cấu trúc bước và chỉ thay input theo một bảng dữ liệu rõ ràng.

### 12.3. Data-driven test

Ví dụ kiểm ngưỡng tuổi:

| Input tuổi | Expected |
|---:|---|
| 17 | Từ chối |
| 18 | Chấp nhận |
| 19 | Chấp nhận |

Có thể triển khai thành một test case tham số hóa với ba bộ dữ liệu nếu mục tiêu và hành vi giống nhau. Nhưng nếu mỗi tuổi kích hoạt một quy trình khác nhau hoặc cần bằng chứng riêng, tách ca sẽ dễ quản lý hơn.

### 12.4. Loại bỏ test lỗi thời

Một test không còn phù hợp có thể:
- trỏ tới requirement đã bỏ;
- kiểm UI đã thay đổi;
- phụ thuộc endpoint cũ;
- có expected không còn đúng;
- không chạy trong nhiều release;
- được thay bằng test tốt hơn.

Trước khi xóa, xác minh không còn traceability hoặc policy yêu cầu lưu. Có thể đánh dấu deprecated, ghi lý do, người duyệt và ngày ngừng sử dụng trước khi xóa khỏi danh mục hoạt động.

## 13. Quản lý flaky test và suite có độ tin cậy thấp

Một suite chứa nhiều flaky test sẽ làm kết quả khó sử dụng. Người dùng mất niềm tin vào pipeline và có thể bỏ qua failure thật.

### 13.1. Phân biệt flaky với defect sản phẩm

Một test pass/fail không ổn định có thể do:
- race condition trong sản phẩm;
- test data dùng chung;
- timing/wait không phù hợp;
- dependency hoặc sandbox chập chờn;
- thứ tự chạy;
- cleanup không hoàn tất;
- tài nguyên môi trường không đủ.

Không mặc định mọi flaky test là lỗi test. Cần giữ log, trace, seed, build và môi trường để điều tra.

### 13.2. Tag và quarantine

Nếu cần tạm quarantine:
- gắn tag hoặc trạng thái rõ;
- ghi lý do và bằng chứng;
- chỉ định owner;
- đặt thời hạn xem lại;
- đánh giá risk coverage bị mất;
- có test thay thế hoặc kiểm tra thủ công nếu cần;
- không đưa test vào suite gate bắt buộc nếu nó tạo tín hiệu không đáng tin mà không có chính sách xử lý.

Quarantine không phải cách đóng issue. Nó là trạng thái quản lý có thời hạn và rủi ro rõ ràng.

### 13.3. Theo dõi độ tin cậy

Có thể theo dõi:
- tỷ lệ flaky theo test;
- số lần retry;
- thời gian triage;
- thời gian test bị quarantine;
- tỷ lệ false alarm;
- suite nào thường bị chặn bởi môi trường.

Không chỉ nhìn pass rate. Một suite 99% pass nhưng thường xuyên retry để xanh có thể kém tin cậy hơn suite 97% pass với failure có thể tái hiện và chẩn đoán rõ.

## 14. Đặt tên và tài liệu hóa suite

Tên suite nên ngắn, rõ mục tiêu và không phụ thuộc vào tên người tạo.

Ví dụ tốt:
- Pre-merge / Fast Regression
- Release / Critical Booking Journeys
- Security / Authorization
- Payment / Provider Integration
- Performance / Search Load
- Maintenance / Database Driver Upgrade

Ví dụ khó hiểu:
- New tests
- Final suite 2
- Test của nhóm A
- Run thứ sáu
- All tests latest

### 14.1. Mô tả suite tối thiểu

Một suite nên có:
- tên và mục tiêu;
- phạm vi in/out;
- tiêu chí chọn test;
- tag/filter hoặc danh sách test ID;
- owner;
- môi trường và dữ liệu;
- dependency;
- cách thực thi;
- thời gian dự kiến;
- điều kiện pass/exit;
- ngày/version review gần nhất.

### 14.2. Phiên bản và thay đổi suite

Khi thêm, bỏ hoặc thay đổi test:
- ghi lý do;
- cập nhật traceability;
- review tác động tới gate;
- thông báo owner liên quan;
- lưu snapshot cho release quan trọng;
- tránh sửa suite giữa lúc đang chạy mà không ghi phiên bản.

Nếu một suite động tự thay đổi theo tag, cần ghi lại tập ID thực tế trong từng run để kết quả có thể tái hiện.

## 15. Ví dụ xuyên suốt: tổ chức test cho hệ thống đặt lịch

### 15.1. Danh mục ca kiểm thử

Giả sử hệ thống có các ca:
- TC-001: đăng nhập bằng tài khoản hợp lệ;
- TC-002: từ chối mật khẩu sai;
- TC-003: tìm bác sĩ theo chuyên khoa;
- TC-004: không hiển thị khung giờ đã kín;
- TC-005: đặt một khung giờ còn trống;
- TC-006: hai khách không thể đặt cùng một slot;
- TC-007: thanh toán thành công;
- TC-008: timeout provider không tạo giao dịch trùng;
- TC-009: hủy lịch theo chính sách;
- TC-010: người dùng không xem được lịch của tài khoản khác;
- TC-011: thông báo xác nhận được gửi đúng;
- TC-012: tìm kiếm chịu tải mục tiêu.

### 15.2. Nhóm theo mục tiêu

| Suite | Các ca minh họa | Mục tiêu |
|---|---|---|
| Smoke | TC-001, TC-003, TC-005, TC-007 | Xác nhận hành trình chính hoạt động |
| Sanity – Booking fix | TC-004, TC-005, TC-006 | Kiểm thay đổi liên quan slot |
| Regression – Booking | TC-003, TC-004, TC-005, TC-006, TC-009 | Phát hiện tác dụng phụ trong booking |
| Release readiness | TC-001 đến TC-011 theo mức rủi ro và phạm vi | Bằng chứng trước release |
| Performance | TC-012 và workload tương ứng | Đánh giá tìm kiếm dưới tải |

### 15.3. Nhóm theo phạm vi

| Suite phạm vi | Các ca |
|---|---|
| Authentication | TC-001, TC-002, TC-010 |
| Availability/Search | TC-003, TC-004, TC-012 |
| Booking | TC-004, TC-005, TC-006, TC-009 |
| Payment | TC-007, TC-008 |
| Notification | TC-011 |
| Authorization | TC-010 |

### 15.4. Nhóm theo đặc tính

| Đặc tính | Các ca minh họa |
|---|---|
| Functional | TC-001, TC-003, TC-005, TC-007, TC-009, TC-011 |
| Security | TC-002, TC-010 |
| Concurrency/data integrity | TC-006, TC-008 |
| Integration | TC-007, TC-008, TC-011 |
| Performance | TC-012 |
| High risk | TC-006, TC-008, TC-010 |
| Automated fast | TC-001, TC-002, TC-003, TC-004, TC-005, TC-010 |
| Requires provider sandbox | TC-007, TC-008 |

Một ca như TC-010 có thể đồng thời nằm trong Authentication, Authorization, Security và Release readiness. Danh mục chỉ lưu một bản test case có ID ổn định; các suite tham chiếu cùng ID.

### 15.5. Chọn test set khi sửa logic giữ slot

Nếu thay đổi logic kiểm tra slot:
- chạy confirmation test cho TC-006;
- chạy sanity suite TC-004, TC-005, TC-006;
- chạy regression Booking gồm TC-003, TC-004, TC-005, TC-006, TC-009;
- cân nhắc TC-010 nếu authorization hoặc dữ liệu lịch thay đổi;
- chạy performance nếu query/locking thay đổi;
- ghi các test blocked nếu sandbox hoặc môi trường concurrency không sẵn sàng.

Cách chọn này liên kết thay đổi với mục tiêu, phạm vi và rủi ro, thay vì chạy tất cả hoặc chỉ chạy test vừa sửa.

## 16. Quy trình tạo và bảo trì test suite

Một quy trình tham khảo:

1. **Xác định mục tiêu:** suite hỗ trợ quyết định nào?
2. **Xác định phạm vi:** tính năng, hành trình, thành phần hoặc dependency nào?
3. **Chọn đặc tính:** cấp độ, loại, rủi ro, automation, thời gian, môi trường.
4. **Chọn test case:** tham chiếu ID có sẵn; chỉ tạo ca mới khi có hành vi cần kiểm chưa được bao phủ.
5. **Kiểm tra tính độc lập:** dữ liệu, thứ tự, cleanup và dependency.
6. **Định nghĩa tiêu chí chạy:** điều kiện môi trường, dữ liệu, entry/exit và trạng thái.
7. **Review:** owner và stakeholder xác nhận phạm vi cùng mục tiêu.
8. **Thực thi thử:** đo thời gian, độ ổn định, bằng chứng và khả năng chẩn đoán.
9. **Đưa vào quy trình:** CI, release checklist hoặc test management.
10. **Bảo trì:** cập nhật theo requirement, defect, kiến trúc và thay đổi rủi ro.

### 16.1. Khi nào cần review lại suite?

- Tính năng hoặc API thay đổi.
- Requirement bị sửa hoặc bỏ.
- Defect production cho thấy thiếu test.
- Test liên tục flaky hoặc blocked.
- Suite quá chậm so với mục tiêu.
- Tag hoặc metadata không còn đúng.
- Một test được thay bằng test khác tốt hơn.
- Release policy hoặc risk profile thay đổi.
- Owner hoặc môi trường không còn tồn tại.

### 16.2. Chỉ số đánh giá suite

Có thể dùng:
- thời gian thực thi theo suite;
- tỷ lệ pass/fail/blocked/not run;
- flaky rate;
- số defect được phát hiện theo vùng;
- risk coverage;
- requirement/feature traceability;
- thời gian từ failure đến triage;
- tỷ lệ test trùng hoặc không còn sử dụng;
- tỷ lệ test có owner và metadata đầy đủ.

Không dùng số lượng test case làm mục tiêu duy nhất. Một suite nhỏ với test oracle tốt và bao phủ rủi ro cao có thể có giá trị hơn hàng trăm ca trùng lặp.

## 17. Những sai lầm thường gặp khi nhóm test case

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Nhóm tất cả test vào một suite | Chạy lâu, khó biết mục tiêu và phạm vi | Tách theo mục tiêu và vùng rủi ro |
| Chỉ nhóm theo folder source code | Bỏ qua hành trình xuyên module và thuộc tính chất lượng | Kết hợp scope với tag/metadata |
| Sao chép test vào nhiều suite | Các bản dễ lệch expected | Tham chiếu cùng test ID |
| Tạo quá nhiều tag tùy ý | Khó lọc, trùng nghĩa, bỏ sót | Quản lý từ vựng tag |
| Suite không có owner | Không ai sửa test lỗi thời | Gán owner và lịch review |
| Suite động không lưu snapshot | Không biết test nào thực sự đã chạy | Lưu danh sách ID theo test run |
| Test phụ thuộc thứ tự ngầm | Chạy riêng hoặc song song dễ fail | Cô lập dữ liệu và khai báo dependency |
| Chỉ dùng pass rate | Che blocked, flaky và risk chưa kiểm | Báo trạng thái và risk coverage riêng |
| Quarantine vô thời hạn | Mất bằng chứng nhưng nhóm quên rủi ro | Owner, hạn xử lý và kiểm tra thay thế |
| Gọi mọi suite là regression | Mục tiêu và phạm vi không rõ | Định nghĩa purpose cụ thể |
| Không loại bỏ test lỗi thời | Kết quả nhiễu, chi phí tăng | Review, deprecate và archive có kiểm soát |

## 18. Bài thực hành: tổ chức bộ kiểm cho thay đổi thanh toán

### Bối cảnh

Một ứng dụng thương mại điện tử có các test case:
- PAY-001: thanh toán bằng thẻ hợp lệ;
- PAY-002: từ chối thẻ hết hạn;
- PAY-003: timeout provider;
- PAY-004: retry cùng idempotency key không tạo giao dịch trùng;
- PAY-005: hoàn tiền toàn phần;
- PAY-006: hoàn tiền vượt số tiền đã thanh toán bị từ chối;
- ORD-001: đơn chuyển sang Paid khi nhận xác nhận hợp lệ;
- ORD-002: callback lặp không tạo side effect trùng;
- AUTH-001: người dùng không xem giao dịch của người khác;
- OPS-001: worker đối soát phục hồi sau khi provider hoạt động lại;
- PERF-001: checkout chịu tải mục tiêu.

Một release thay đổi HTTP client và retry policy. Nhóm chỉ có 30 phút cho kiểm tra nhanh trước merge và một cửa sổ dài hơn trước release.

### 18.1. Nhiệm vụ

1. Tạo các suite theo mục tiêu.
2. Nhóm các ca theo phạm vi nghiệp vụ.
3. Gắn đặc tính: test level/type, risk, automation, dependency và duration.
4. Chọn test set cho 30 phút trước merge.
5. Chọn test set cho release readiness.
6. Nêu test nào cần provider sandbox hoặc môi trường dài hạn.
7. Xác định test nào cần chạy độc lập hoặc theo thứ tự.
8. Đề xuất cách báo cáo nếu PAY-003 bị blocked.

### 18.2. Gợi ý tổ chức

**Theo mục tiêu:**
- Pre-merge fast: PAY-001, PAY-002, PAY-004, ORD-001, AUTH-001 nếu môi trường cho phép.
- Payment retry sanity: PAY-003, PAY-004, ORD-002.
- Regression payment/order: PAY-001 đến PAY-006, ORD-001, ORD-002.
- Release readiness: payment/order/auth/ops cùng PERF-001 theo risk và thời gian.
- Recovery/operations: OPS-001.

**Theo phạm vi:**
- Payment: PAY-001 đến PAY-006.
- Order state: ORD-001, ORD-002.
- Authorization: AUTH-001.
- Operations/reconciliation: OPS-001.
- Performance: PERF-001.

**Theo đặc tính:**
- Functional: PAY-001, PAY-002, PAY-005, PAY-006, ORD-001.
- Reliability/integration: PAY-003, PAY-004, ORD-002, OPS-001.
- Security: AUTH-001.
- Performance: PERF-001.
- High risk: PAY-003, PAY-004, PAY-006, ORD-002.
- External sandbox: PAY-001 đến PAY-006, tùy test setup.
- Long-running: OPS-001 nếu cần cửa sổ phục hồi dài.

**Test set 30 phút:** chọn smoke và các ca nhanh có liên quan trực tiếp đến HTTP client/retry, đồng thời bảo đảm môi trường có thể cung cấp tín hiệu. Không giả định test sandbox dài có thể hoàn thành trong cửa sổ này.

**Release readiness:** bổ sung regression payment/order, authorization, recovery và performance theo tiêu chí. Lưu snapshot test ID, build, môi trường, dữ liệu và trạng thái.

**PAY-003 blocked:** ghi BLOCKED, lý do sandbox không sẵn sàng, phạm vi chưa có bằng chứng, owner và thời điểm kiểm lại. Không đánh dấu pass hoặc bỏ qua mà không nêu rủi ro.

### Câu hỏi tự kiểm tra

1. Test case và test suite khác nhau như thế nào?
2. Test set và test run khác nhau ở đâu?
3. Ba trục nhóm theo mục tiêu, phạm vi và đặc tính trả lời những câu hỏi nào?
4. Vì sao một test case có thể thuộc nhiều suite?
5. Smoke suite khác sanity suite như thế nào?
6. Vì sao release readiness suite có thể kết hợp nhiều loại test?
7. Phân biệt test level và test type.
8. Metadata và tag giúp chọn test set ra sao?
9. Vì sao nên ưu tiên test độc lập và ghi dependency rõ?
10. Khi nào nên dùng suite tĩnh và suite động?
11. Requirement coverage khác test execution pass rate như thế nào?
12. Vì sao quarantine test cần owner và hạn xem lại?
13. Khi nào nên tách test case thay vì tham số hóa?
14. Nếu một suite động thay đổi theo tag, cần lưu gì để tái hiện test run?

**Định hướng trả lời:** (1) Test case mô tả hành vi cần kiểm; suite nhóm các ca theo mục tiêu. (2) Test set là lựa chọn; test run là lần thực thi trong điều kiện cụ thể. (3) Mục tiêu nói vì sao chạy, phạm vi nói vùng nào, đặc tính nói điểm chung về tầng/loại/rủi ro/cách chạy. (4) Vì một ca có thể phục vụ nhiều quyết định; tham chiếu cùng ID tránh bản sao. (5) Smoke kiểm sức khỏe cơ bản của build; sanity kiểm thay đổi cụ thể. (6) Release cần bằng chứng từ nhiều vùng và thuộc tính chất lượng. (7) Level mô tả phạm vi đối tượng, type mô tả mục tiêu/thuộc tính. (8) Lọc ca theo điều kiện thay đổi và rủi ro. (9) Giảm lỗi do state dùng chung và hỗ trợ chạy riêng/song song. (10) Suite tĩnh cho danh sách cố định/audit; động cho lọc theo metadata. (11) Requirement coverage nói yêu cầu có test liên kết; pass rate nói kết quả của tập đã chạy. (12) Để biết rủi ro bị mất và có kế hoạch khôi phục độ tin cậy. (13) Khi mục tiêu, expected hoặc tiền điều kiện khác nhau đáng kể. (14) Lưu snapshot test ID, version, build, environment và data.

## 19. Checklist thiết kế và bảo trì test suite

**Mục tiêu và cấu trúc**
- [ ] Mỗi suite có mục tiêu và người dùng rõ?
- [ ] Phạm vi in/out được mô tả?
- [ ] Đã phân biệt mục tiêu, phạm vi và đặc tính?
- [ ] Suite có cấu trúc vừa đủ, không quá sâu hoặc quá rộng?
- [ ] Test case được tham chiếu bằng ID ổn định?

**Metadata và thực thi**
- [ ] Test có tag/metadata theo từ vựng thống nhất?
- [ ] Cấp độ, loại, rủi ro và cách thực thi được phân biệt?
- [ ] Môi trường, dữ liệu và dependency được ghi?
- [ ] Test độc lập hoặc dependency được khai báo rõ?
- [ ] Chạy song song không gây xung đột dữ liệu?
- [ ] Suite có tiêu chí chọn, thứ tự và exit criteria?

**Bao phủ và bảo trì**
- [ ] Requirement, feature và risk coverage được đo riêng?
- [ ] Pass, fail, blocked, skipped và not run được báo riêng?
- [ ] Test trùng lặp và lỗi thời được review?
- [ ] Flaky/quarantine có owner, lý do và hạn xem lại?
- [ ] Suite động có snapshot test ID cho từng run quan trọng?
- [ ] Owner, version và ngày review được lưu?
- [ ] Thay đổi suite có được đánh giá ảnh hưởng đến release gate?

---

**Ghi nhớ:** Nhóm test case hiệu quả bắt đầu từ câu hỏi **chạy để làm gì, kiểm tra vùng nào và các ca có đặc tính gì chung**. Mục tiêu, phạm vi và đặc tính là những chiều phân loại bổ sung; một test case có thể được tái sử dụng trong nhiều suite thông qua ID và metadata thay vì sao chép. Suite cần có owner, điều kiện, dữ liệu, dependency, tiêu chí thực thi và cách báo cáo rõ. Khi chọn test set cho một thay đổi hoặc release, hãy dựa trên impact và risk, ghi nhận cả phần chưa chạy, đồng thời duy trì suite bằng cách loại bỏ trùng lặp, xử lý flaky test và cập nhật traceability.
