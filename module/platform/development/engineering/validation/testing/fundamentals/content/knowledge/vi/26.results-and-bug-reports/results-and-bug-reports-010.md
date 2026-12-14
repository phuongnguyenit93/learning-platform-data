# Trao đổi trường hợp không tái hiện được hoặc yêu cầu chưa thống nhất

> **Chương: Kết quả và báo lỗi** · Mô-đun **VALIDATION_TESTING_FUNDAMENTALS**  
> Trong quá trình kiểm thử, có hai tình huống thường làm nhóm mất nhiều thời gian: một hiện tượng được báo cáo nhưng tester/developer không tái hiện được; hoặc các bên chưa thống nhất hệ thống phải hành xử thế nào vì requirement mơ hồ, thiếu điều kiện hay có nguồn mâu thuẫn. Hai tình huống này cần cách xử lý khác nhau. Với lỗi không tái hiện được, nhóm cần làm rõ điều kiện, dữ liệu, môi trường, thời điểm và bằng chứng để thu hẹp hiện tượng. Với yêu cầu chưa thống nhất, nhóm cần tìm đúng owner, xác nhận oracle và ghi lại quyết định trước khi kết luận pass/fail. Bài học này hướng dẫn trao đổi trung lập, điều tra có hệ thống, quản lý giả thuyết và quyết định, đồng thời giữ cho test result và bug report có thể truy vết.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt lỗi không tái hiện được với defect đã được bác bỏ, test không ổn định, lỗi môi trường và thiếu evidence.
2. Phân biệt vấn đề tái hiện với vấn đề requirement chưa rõ hoặc các bên chưa thống nhất expected result.
3. Thu thập thông tin ban đầu và bằng chứng theo cách trung lập, có thể kiểm tra lại.
4. Lập giả thuyết về điều kiện gây lỗi và kiểm tra từng giả thuyết có kiểm soát.
5. Ghi rõ build, môi trường, dữ liệu, thời điểm, bước thực hiện, tần suất và observation point.
6. Đặt câu hỏi làm rõ requirement về thuật ngữ, điều kiện, biên, ngoại lệ, quyền ưu tiên và trạng thái.
7. Xác định người có thẩm quyền quyết định và lưu decision log/version để làm oracle thống nhất.
8. Chọn trạng thái báo cáo phù hợp như fail, blocked, inconclusive hoặc cannot reproduce theo quy trình.
9. Viết bug report và yêu cầu làm rõ đủ rõ để người nhận biết cần kiểm tra hoặc quyết định điều gì.
10. Phối hợp giữa tester, developer, product owner, business analyst và vận hành mà không quy kết lỗi khi chưa có bằng chứng.

## 2. Phân biệt hai tình huống

### 2.1. Không tái hiện được (Cannot Reproduce)

Đây là tình huống một người hoặc một nhóm nhận được báo cáo về một hiện tượng nhưng chưa thể tạo lại hiện tượng đó trong điều kiện hiện có.

Ví dụ:

- Người dùng báo ứng dụng tự đăng xuất, nhưng tester thử nhiều lần không gặp.
- API đôi lúc timeout, nhưng chạy lại trong QA đều thành công.
- Một đơn bị tính phí sai ở production, nhưng dữ liệu và trạng thái hiện tại không còn giống lúc xảy ra.
- Test fail trong CI nhưng pass khi chạy trên máy developer.

Không tái hiện được chỉ mô tả trạng thái điều tra hiện tại. Nó không chứng minh defect không tồn tại hoặc người báo cáo đã thao tác sai.

### 2.2. Yêu cầu chưa thống nhất (Unclear or Conflicting Requirement)

Đây là tình huống chưa có căn cứ đủ rõ hoặc đủ thẩm quyền để xác định hành vi đúng.

Ví dụ:

- Tài liệu nói đơn từ 500.000 VND được miễn phí giao hàng, nhưng bảng quyết định ghi phải lớn hơn 500.000 VND.
- Một bên hiểu “khóa tài khoản” là không cho đăng nhập; bên khác hiểu chỉ chặn giao dịch.
- API contract cho phép trường rỗng, nhưng acceptance criteria yêu cầu trường bắt buộc.
- Không rõ thời điểm bắt đầu tính thời hạn là lúc tạo đơn hay lúc thanh toán thành công.

Đây không đơn thuần là lỗi test hoặc lỗi implementation. Nhóm cần xác nhận rule, owner, version và phạm vi áp dụng trước khi chốt expected result.

### 2.3. Bảng phân biệt

| Tình huống | Điều chưa rõ | Hành động chính |
| --- | --- | --- |
| Không tái hiện được | Hiện tượng xảy ra trong điều kiện nào? | Thu thập evidence, thu hẹp điều kiện và tái hiện |
| Test flaky | Vì sao kết quả thay đổi giữa các lần chạy? | Kiểm tra timing, shared state, race và dependency |
| Môi trường không ổn định | Test có được chạy trong điều kiện hợp lệ không? | Xác minh môi trường, dependency và cấu hình |
| Thiếu evidence | Có đủ thông tin để điều tra không? | Yêu cầu bổ sung dữ liệu, thời điểm và bước thực hiện |
| Requirement mơ hồ | Hành vi đúng được định nghĩa thế nào? | Làm rõ với owner và cập nhật test basis |
| Requirement mâu thuẫn | Nguồn nào có thẩm quyền và version nào có hiệu lực? | Đối chiếu nguồn, xin quyết định và lưu decision log |

Không nên dùng trạng thái “cannot reproduce” để xử lý một yêu cầu chưa rõ. Ngược lại, không yêu cầu product owner quyết định một vấn đề kỹ thuật có thể được xác minh bằng log, trace hoặc test data.

## 3. Vì sao một lỗi có thể không tái hiện được?

Hiện tượng có thể phụ thuộc vào nhiều yếu tố. Hãy xem xét các nhóm sau trước khi kết luận.

### 3.1. Dữ liệu và trạng thái ban đầu

- Bản ghi đã bị cập nhật hoặc xóa.
- Tài khoản có role, trạng thái hoặc lịch sử khác.
- Dữ liệu chỉ tồn tại trong một khoảng thời gian.
- Một request trước đó đã tạo side effect.
- Cache, session hoặc token đã thay đổi.
- Test data trên QA không đại diện cho dữ liệu lúc lỗi xảy ra.

### 3.2. Môi trường và cấu hình

- Build hoặc commit khác nhau.
- Feature flag khác.
- Runtime, dependency hoặc schema version khác.
- Endpoint, certificate, DNS hoặc network khác.
- Quyền truy cập và identity provider khác.
- Múi giờ, locale hoặc cấu hình thời gian khác.

### 3.3. Thời điểm và tính bất đồng bộ

- Lỗi chỉ xuất hiện trong một cửa sổ thời gian.
- Background job hoặc scheduler chạy trễ.
- Event đến không đúng thứ tự.
- Token hết hạn hoặc refresh đồng thời.
- Race condition chỉ xuất hiện khi có tải.
- Timeout xảy ra ngẫu nhiên do dependency.

### 3.4. Tác nhân và thao tác

- Người dùng có nhiều tab hoặc thiết bị.
- Request được gửi lặp do double-click hoặc retry.
- Trình duyệt, thiết bị, network hoặc extension khác nhau.
- Một thao tác trước đó không được ghi lại.
- Quyền hoặc tenant context khác nhau.

### 3.5. Cách quan sát

- Hiện tượng chỉ xảy ra trong UI nhưng test chỉ gọi API.
- Log bị sampling hoặc thiếu correlation ID.
- Evidence được chụp sau khi trạng thái đã thay đổi.
- Một response tức thời được hiểu nhầm là trạng thái cuối.
- Hệ thống eventual consistency chưa hoàn tất khi tester quan sát.

### 3.6. Lỗi trong test hoặc công cụ

- Test setup không tái tạo đúng tiền điều kiện.
- Test runner retry hoặc cleanup làm thay đổi hiện tượng.
- Clock, random seed hoặc fixture dùng chung.
- Mock thay thế chính dependency đang gây lỗi.
- Assertion quan sát sai field hoặc sai thời điểm.

## 4. Phản hồi ban đầu khi nhận báo cáo không tái hiện được

Mục tiêu của phản hồi đầu tiên là bảo toàn thông tin và thống nhất bước điều tra tiếp theo, không phải quyết định ngay ai đúng.

### 4.1. Xác nhận hiện tượng đã nhận

Nên ghi nhận:

- Hiện tượng người báo cáo mô tả.
- Thời điểm hoặc khoảng thời gian xảy ra.
- Mức ảnh hưởng được biết đến.
- Tài khoản/role/tenant đã được dùng, ở dạng đã che thông tin nhạy cảm.
- Build, môi trường, thiết bị hoặc client nếu biết.
- Evidence hiện có và evidence còn thiếu.

Tránh phản hồi như “bên tôi không bị”, “không thể xảy ra” hoặc “người dùng thao tác sai” khi chưa điều tra. Cách diễn đạt đó biến thiếu bằng chứng thành kết luận.

### 4.2. Mẫu phản hồi trung lập

> Cảm ơn bạn đã báo cáo. Nhóm đã thử tái hiện hiện tượng trong môi trường QA hiện có nhưng chưa quan sát lại được. Kết quả này chưa đủ để kết luận hiện tượng không tồn tại. Để thu hẹp điều kiện, nhóm cần thêm thời điểm xảy ra, mã giao dịch/request, build hoặc phiên bản client và các bước ngay trước khi lỗi xuất hiện. Nếu có thể, vui lòng cung cấp ảnh/video hoặc thông báo lỗi đã che thông tin nhạy cảm. Nhóm sẽ đối chiếu log/trace theo định danh được cung cấp và cập nhật kết quả điều tra.

### 4.3. Đặt câu hỏi có thể trả lời

Thay vì hỏi “Bạn có thể mô tả rõ hơn không?”, hãy hỏi từng dữ kiện cụ thể:

- Lỗi xảy ra lần đầu hay đã xảy ra nhiều lần?
- Thời điểm gần nhất là khi nào, theo múi giờ nào?
- Có request ID, transaction ID hoặc mã đơn không?
- Thao tác ngay trước khi lỗi xảy ra là gì?
- Có mở nhiều tab/thiết bị hoặc gửi lại request không?
- Tài khoản có role/tenant nào?
- Hiện tượng có tự hết sau khi refresh, đăng nhập lại hoặc thử lại không?
- Có ảnh, video, response hoặc thông báo lỗi không?

Không yêu cầu người dùng gửi mật khẩu, token, cookie hoặc dữ liệu nhạy cảm. Dùng định danh đã được phê duyệt để truy vết.

## 5. Quy trình điều tra lỗi không tái hiện được

```mermaid
flowchart TD
    A["Nhận báo cáo hiện tượng"] --> B["Ghi nhận impact và evidence hiện có"]
    B --> C{"Có đủ điều kiện tối thiểu để điều tra?"}
    C -->|Chưa| D["Yêu cầu bổ sung thông tin cụ thể"]
    D --> B
    C -->|Có| E["Đối chiếu build, môi trường, dữ liệu và thời điểm"]
    E --> F["Lập giả thuyết có thể kiểm tra"]
    F --> G["Tái hiện từng giả thuyết có kiểm soát"]
    G --> H{"Quan sát lại được hiện tượng?"}
    H -->|Có| I["Lưu steps, actual result và evidence"]
    I --> J["Phân loại, đánh giá impact và chuyển xử lý"]
    H -->|Chưa| K["Mở rộng kiểm tra timing, concurrency, dependency"]
    K --> L{"Còn hướng điều tra có giá trị?"}
    L -->|Có| F
    L -->|Không| M["Ghi rõ chưa tái hiện, phạm vi đã thử và điều kiện theo dõi"]
```

### 5.1. Bước 1 — Ghi nhận impact trước khi tái hiện

Xác định:

- Người dùng hoặc nghiệp vụ nào bị ảnh hưởng?
- Có mất dữ liệu, giao dịch trùng, sai quyền hoặc rủi ro bảo mật không?
- Hiện tượng còn đang xảy ra hay chỉ xảy ra một lần?
- Có workaround an toàn không?
- Có cần bảo toàn log, audit hoặc transaction reference trước khi hết thời hạn lưu?

Nếu có dấu hiệu ảnh hưởng nghiêm trọng tới dữ liệu, giao dịch hoặc bảo mật, cần chuyển tới owner/on-call theo quy trình sự cố ngay cả khi chưa tái hiện được. Không chờ tái hiện hoàn hảo mới thông báo rủi ro.

### 5.2. Bước 2 — Thu thập metadata

| Nhóm | Thông tin cần có |
| --- | --- |
| Sản phẩm | Service/module, build, commit, release hoặc client version |
| Môi trường | Production/QA/staging, region, tenant, feature flag |
| Thời gian | Timestamp, timezone, khoảng xảy ra và thời lượng |
| Request | Request ID, correlation ID, transaction/order ID đã được phép |
| Tài khoản | Role, trạng thái và loại tenant; tránh lộ danh tính không cần thiết |
| Thiết bị/client | OS, browser/app version, device/network nếu liên quan |
| Dữ liệu | Trạng thái trước/sau và dữ liệu đã redacted |
| Thao tác | Các bước trước, trong và sau hiện tượng |
| Evidence | Screenshot/video, response, log, trace, metric hoặc audit |

Thiếu một trường không có nghĩa phải dừng toàn bộ điều tra. Ghi rõ trường nào đã có, trường nào chưa có và trường nào không thể thu thập.

### 5.3. Bước 3 — Tái tạo bối cảnh gần nhất có thể

Đối chiếu build, cấu hình, role, dữ liệu, dependency và thời điểm. Nếu không thể dùng production data, tạo dữ liệu tổng hợp có cùng đặc tính liên quan:

- Cùng trạng thái nghiệp vụ.
- Cùng loại quyền.
- Cùng cấu hình feature flag.
- Cùng chuỗi request hoặc trạng thái chuyển tiếp.
- Cùng quy mô/tần suất nếu rủi ro liên quan tải.

Không sao chép dữ liệu production nhạy cảm sang QA nếu chưa được phép và chưa có biện pháp bảo vệ.

### 5.4. Bước 4 — Lập giả thuyết

Mỗi giả thuyết nên có:

- Điều kiện có thể gây ra hiện tượng.
- Bằng chứng ủng hộ hoặc phản bác.
- Cách thử an toàn.
- Kết quả dự kiến nếu giả thuyết đúng.

Ví dụ:

| Giả thuyết | Bằng chứng cần tìm | Cách kiểm tra |
| --- | --- | --- |
| Session hết hạn trong khi request đang xử lý | Token expiry, refresh log, timestamp | Tái hiện với clock/session có kiểm soát |
| Request được gửi hai lần | Duplicate request ID, idempotency key | Gửi lại có kiểm soát trong sandbox |
| Event đến trễ | Event timestamp, consumer lag | Theo dõi correlation ID qua producer/consumer |
| Chỉ một feature flag gây lỗi | Config snapshot và rollout history | So sánh cấu hình, thử trên môi trường an toàn |
| Lỗi do dữ liệu đặc biệt | Record state và data shape đã redacted | Tạo synthetic data tương đương |

Không lập quá nhiều giả thuyết không thể kiểm chứng. Ưu tiên giả thuyết có khả năng giải thích hiện tượng, impact cao và cách kiểm tra an toàn.

### 5.5. Bước 5 — Thay đổi từng yếu tố

Khi tái hiện, thay đổi một yếu tố mỗi lần nếu có thể:

- Cùng build, thay đổi dữ liệu.
- Cùng dữ liệu, thay đổi role.
- Cùng role, thay đổi feature flag.
- Cùng cấu hình, thay đổi concurrency.
- Cùng điều kiện, thay đổi client/browser.

Nếu thay đổi nhiều yếu tố cùng lúc, khi kết quả khác đi sẽ khó biết yếu tố nào tạo ra khác biệt.

### 5.6. Bước 6 — Ghi lại kết quả cả khi không tái hiện được

Ghi:

- Số lần thử và khoảng thời gian.
- Môi trường/build/config đã dùng.
- Dữ liệu và điều kiện đã tạo.
- Những giả thuyết đã kiểm tra.
- Evidence thu được.
- Giới hạn của phép thử.
- Hướng theo dõi hoặc điều tra tiếp theo.

Không ghi “đã kiểm tra tất cả” nếu phạm vi thực tế chỉ gồm một môi trường và vài lần chạy.

## 6. Tái hiện lỗi gián đoạn và flaky behavior

Một lỗi gián đoạn có thể xảy ra theo xác suất hoặc chỉ khi một số điều kiện đồng thời xuất hiện. Việc chạy lại nhiều lần có ích, nhưng cần có thiết kế.

### 6.1. Phân biệt intermittent defect và flaky test

| Hiện tượng | Đặc điểm | Hướng điều tra |
| --- | --- | --- |
| Intermittent product defect | Hành vi sản phẩm thỉnh thoảng sai trong điều kiện nhất định | Dữ liệu, tải, concurrency, dependency và state transition |
| Flaky test | Cùng build/điều kiện nhưng test lúc pass lúc fail do test hoặc môi trường | Timing, shared state, cleanup, random, selector và wait condition |
| External instability | Dependency ngoài có phản hồi không ổn định | Provider status, rate limit, network và sandbox |
| Environment drift | Cấu hình hoặc phiên bản môi trường thay đổi | Config diff, deployment history và runtime |

Không gắn nhãn flaky chỉ vì test khó tái hiện. Cần xác định liệu sản phẩm có hành vi sai thật hay test harness tạo nhiễu.

### 6.2. Chạy lặp có kiểm soát

Khi lặp:

- Giữ build và cấu hình cố định.
- Dùng dữ liệu riêng hoặc reset theo quy trình.
- Ghi seed và thứ tự thực thi.
- Ghi số lần chạy, số lần lỗi và khoảng thời gian.
- Thu thập evidence ở mỗi lần fail.
- Tránh retry làm mất dấu failure đầu tiên.

Nếu một test fail 1 lần trong 100 lần chạy, ghi tỷ lệ quan sát được và điều kiện chạy; không suy ra xác suất thực tế của production chỉ từ mẫu nhỏ đó.

### 6.3. Concurrency và race condition

Nếu nghi ngờ concurrency:

- Xác định tài nguyên bị tranh chấp.
- Dùng barrier/latch hoặc công cụ tải để tạo thời điểm đồng thời có kiểm soát.
- Ghi request ID và thứ tự sự kiện.
- Kiểm tra invariant cuối, không chỉ từng response.
- Giới hạn tải và tránh gây tác động ngoài phạm vi cho phép.

Không chạy thử tải hoặc thao tác phá hủy trên production nếu chưa có phê duyệt và biện pháp bảo vệ.

### 6.4. Eventual consistency

Nếu hệ thống xử lý bất đồng bộ, xác định mốc nào được kỳ vọng hoàn tất và trong thời hạn nào. Dùng polling theo SLA/contract; ghi thời gian bắt đầu, thời gian đạt trạng thái và correlation ID. Không kết luận lỗi chỉ vì read model chưa cập nhật ngay nếu contract cho phép độ trễ.

## 7. Khi nào cần chuyển từ “không tái hiện được” sang trạng thái khác?

Không nên để một ticket ở trạng thái mơ hồ vô thời hạn. Cần ghi trạng thái theo quy trình của nhóm:

| Trạng thái | Điều kiện dùng | Ghi chú |
| --- | --- | --- |
| New/Open | Báo cáo vừa được nhận | Chưa đủ điều tra |
| Needs information | Thiếu dữ kiện cần thiết từ người báo cáo hoặc hệ thống | Nêu rõ thông tin cần bổ sung |
| In investigation | Có giả thuyết và đang kiểm tra | Ghi owner và bước tiếp theo |
| Reproduced | Đã tái hiện và lưu evidence | Có thể chuyển sang defect triage |
| Cannot reproduce | Đã thử trong phạm vi ghi nhận nhưng chưa quan sát lại | Không đồng nghĩa defect không tồn tại |
| Blocked | Không thể tiếp tục vì dependency/quyền/môi trường | Nêu điều kiện để bỏ blocked |
| Resolved / Fixed | Đã có thay đổi xử lý | Cần retest và regression theo scope |
| Closed / Not a defect | Có căn cứ cho thấy không có sai lệch theo requirement hiện hành | Ghi rõ oracle và lý do |
| Deferred / Monitoring | Chưa thể tái hiện nhưng cần theo dõi do impact hoặc rủi ro | Nêu owner, tín hiệu và thời hạn xem lại |

Tên trạng thái tùy công cụ. Cần tuân thủ workflow dự án và giữ lịch sử chuyển trạng thái. Không đóng “not a defect” chỉ vì một lần thử không gặp lại.

## 8. Khi yêu cầu chưa thống nhất

Nếu không biết hành vi nào đúng, nhóm chưa có oracle đủ chắc để đánh giá actual result.

### 8.1. Dấu hiệu requirement chưa rõ

- Dùng từ định tính không có tiêu chí đo.
- Thiếu điều kiện đầu vào hoặc trạng thái ban đầu.
- Không nói rõ biên: lớn hơn hay lớn hơn hoặc bằng.
- Thiếu ngoại lệ theo role, tenant, khu vực hoặc loại giao dịch.
- Không xác định thứ tự ưu tiên giữa các quy tắc.
- Không nói rõ thời điểm bắt đầu/kết thúc SLA hoặc thời hạn.
- Acceptance criteria và API contract mâu thuẫn.
- Hai stakeholder đưa ra kỳ vọng khác nhau.
- Một yêu cầu thay đổi nhưng test basis chưa cập nhật.

### 8.2. Phân loại điều chưa rõ

| Loại | Ví dụ | Câu hỏi cần làm rõ |
| --- | --- | --- |
| Thuật ngữ | “Người dùng hoạt động” | Hoạt động trong khoảng thời gian nào và theo hành động nào? |
| Biên | “Từ 500.000 VND” | 500.000 có được bao gồm không? |
| Phạm vi | “Áp dụng cho đơn nội địa” | Có loại trừ vùng xa, hàng cồng kềnh hoặc tenant nào không? |
| Thời gian | “Trong 24 giờ” | Tính từ lúc tạo, thanh toán hay xác nhận? Theo UTC hay timezone nào? |
| Ưu tiên | Hai chính sách cùng áp dụng | Rule nào được ưu tiên nếu xung đột? |
| Trạng thái | “Hủy đơn thành công” | Đơn ở trạng thái nào, payment/reservation xử lý ra sao? |
| Phi chức năng | “Phản hồi nhanh” | Workload, percentile, môi trường và ngưỡng nào? |
| Quyền | “Quản trị viên có thể xem” | Role nào, tenant nào và field nào được xem? |

### 8.3. Không tự chọn một cách hiểu

Tester có thể đề xuất các cách hiểu và nêu tác động, nhưng không tự biến giả định thành yêu cầu chính thức. Nếu phải tiếp tục test trước khi có quyết định, ghi:

- Giả định đang dùng.
- Người/nhóm đã xác nhận hoặc chưa xác nhận.
- Test nào bị ảnh hưởng.
- Kết quả tạm thời không dùng để chốt release ở phạm vi nào.
- Quyết định cần có trước mốc nào.

## 9. Quy trình làm rõ requirement

```mermaid
flowchart TD
    A["Phát hiện yêu cầu mơ hồ hoặc mâu thuẫn"] --> B["Trích dẫn nguồn và version liên quan"]
    B --> C["Mô tả các cách hiểu có thể có"]
    C --> D["Nêu ví dụ, biên và impact của từng cách hiểu"]
    D --> E["Xác định owner có thẩm quyền"]
    E --> F["Thảo luận và chốt quyết định"]
    F --> G["Cập nhật requirement/acceptance criteria/contract"]
    G --> H["Cập nhật expected result và test cases"]
    H --> I["Lưu decision log và traceability"]
```

### 9.1. Bước 1 — Trích dẫn nguồn cụ thể

Ghi tên tài liệu/requirement ID, version, section và ngày hiệu lực nếu có. Nếu nguồn là trao đổi miệng, ghi người tham gia và thời điểm; yêu cầu xác nhận bằng kênh được dự án công nhận.

### 9.2. Bước 2 — Mô tả các cách hiểu

Không chỉ nói “requirement chưa rõ”. Viết các phương án cụ thể:

- Cách hiểu A: ngưỡng được bao gồm.
- Cách hiểu B: ngưỡng không được bao gồm.
- Cách hiểu C: ngưỡng áp dụng khác theo loại khách hàng.

### 9.3. Bước 3 — Đưa ví dụ có thể quyết định

Chọn input làm lộ khác biệt giữa các cách hiểu:

- Ngay dưới biên.
- Đúng tại biên.
- Ngay trên biên.
- Trạng thái ngoại lệ.
- Tổ hợp role/tenant/khu vực có rủi ro.

Ví dụ cụ thể giúp stakeholder thấy quyết định ảnh hưởng tới hành vi nào.

### 9.4. Bước 4 — Xác định decision owner

Tùy loại câu hỏi:

- Product owner/business owner: mục tiêu và quy tắc nghiệp vụ.
- Business analyst: diễn giải, phạm vi và tính nhất quán của requirement.
- Security/privacy owner: quyền, dữ liệu và chính sách bảo vệ.
- Architect/technical owner: contract kỹ thuật, khả năng tương thích và giới hạn hệ thống.
- Operations/SRE: SLA, vận hành, khôi phục và quan sát.

Tester cung cấp ví dụ, risk và khả năng kiểm thử; người có thẩm quyền theo governance của tổ chức mới chốt quy tắc.

### 9.5. Bước 5 — Ghi quyết định và cập nhật test basis

Sau khi thống nhất:

- Ghi quyết định, người quyết định và ngày.
- Cập nhật requirement/acceptance criteria hoặc contract có version.
- Ghi rule cũ bị thay thế nếu có.
- Cập nhật expected result, test data và traceability.
- Đánh giá test/regression bị ảnh hưởng.

Không chỉ sửa test expected mà bỏ qua nguồn requirement; điều đó khiến lần sau nhóm không biết vì sao test thay đổi.

## 10. Đặt câu hỏi làm rõ hiệu quả

Một câu hỏi tốt phải giúp người có thẩm quyền đưa ra quyết định cụ thể.

### 10.1. Hỏi về thuật ngữ

- “Tài khoản hoạt động” được xác định bởi đăng nhập gần nhất hay bất kỳ giao dịch nào?
- “Đơn hoàn tất” là đã giao hàng, đã xác nhận nhận hàng hay hết thời hạn khiếu nại?
- “Khách hàng mới” được tính theo tài khoản, số điện thoại hay lịch sử giao dịch?

### 10.2. Hỏi về điều kiện và biên

- Điều kiện có bao gồm đúng giá trị biên không?
- So sánh trước hay sau giảm giá/thuế?
- Giá trị null, rỗng, 0 hoặc âm được xử lý thế nào?
- Nếu hai điều kiện cùng đúng, quy tắc nào ưu tiên?

### 10.3. Hỏi về thời gian

- Mốc bắt đầu tính thời hạn là sự kiện nào?
- Dùng UTC hay timezone nghiệp vụ?
- Có tính cuối tuần/ngày nghỉ không?
- Hệ thống xử lý thế nào khi sự kiện đến trễ hoặc trùng?

### 10.4. Hỏi về trạng thái và side effect

- Khi thao tác bị từ chối, dữ liệu có được thay đổi không?
- Có phát event hoặc gửi thông báo không?
- Nếu provider timeout nhưng giao dịch có thể đã thành công, trạng thái nào được lưu?
- Callback lặp có được chấp nhận và xử lý idempotent không?

### 10.5. Hỏi về tiêu chí chấp nhận

- Bằng chứng nào đủ để xác nhận hoàn tất?
- Có ngưỡng định lượng không?
- Môi trường, tải và dữ liệu nào áp dụng?
- Ai xác nhận kết quả cuối?
- Những trường hợp nào được phép ngoại lệ?

## 11. Khi các nguồn requirement mâu thuẫn

Không phải tài liệu nào cũng có cùng mức thẩm quyền. Hãy xác định:

- Nguồn nào là nguồn chính thức?
- Version nào đang có hiệu lực?
- Có quyết định thay đổi gần đây không?
- Contract được tạo từ requirement nào?
- Có ghi nhận ngoại lệ hoặc quyết định tạm thời không?
- Ai có quyền xác nhận ưu tiên khi hai nguồn mâu thuẫn?

### 11.1. Ví dụ mâu thuẫn

Giả sử:

- Acceptance criteria AC-12: miễn phí khi tổng đơn từ 500.000 VND.
- API contract v2: miễn phí khi tổng đơn lớn hơn 500.000 VND.
- Product owner trao đổi miệng: muốn áp dụng cho mọi đơn đủ 500.000 VND.

Không tự chọn một trong ba. Hãy:

1. Trích dẫn cả hai nguồn có version.
2. Nêu rõ khác biệt tại giá trị 500.000 VND.
3. Nêu impact: phí bị tính sai hoặc áp dụng không đồng nhất giữa UI/API.
4. Xin product owner/owner có thẩm quyền xác nhận rule.
5. Cập nhật contract/acceptance criteria và test basis theo quyết định.

### 11.2. Không dùng thứ tự thời gian làm quy tắc duy nhất

Tài liệu mới hơn không luôn có thẩm quyền cao hơn nếu nó là bản nháp hoặc chưa được phê duyệt. Ngược lại, một tài liệu cũ có thể đã bị thay thế. Cần kiểm tra trạng thái phê duyệt, owner và version hiệu lực theo governance.

## 12. Decision log và quản lý giả định

Decision log giúp nhóm hiểu vì sao expected result hoặc test case thay đổi.

### 12.1. Trường thông tin nên ghi

| Trường | Nội dung |
| --- | --- |
| Decision ID | Mã quyết định |
| Question | Vấn đề cần giải quyết |
| Context | Requirement, contract, version và phạm vi |
| Options | Các cách hiểu/phương án |
| Decision | Phương án được chọn |
| Rationale | Lý do và trade-off |
| Owner | Người/nhóm có thẩm quyền |
| Date | Thời điểm quyết định |
| Effective version | Version hoặc mốc bắt đầu áp dụng |
| Impact | Test, API, dữ liệu, vận hành hoặc người dùng bị ảnh hưởng |
| Follow-up | Việc cần cập nhật và người phụ trách |

### 12.2. Phân biệt decision với assumption

- **Decision:** đã được người có thẩm quyền xác nhận.
- **Assumption:** giả định tạm thời để tiếp tục công việc.

Không ghi assumption như decision. Mọi test dựa trên assumption cần được đánh dấu phạm vi và xem lại khi có quyết định chính thức.

### 12.3. Mẫu decision log

```text
Decision ID: DEC-SHIP-014
Question: Ngưỡng miễn phí giao hàng có bao gồm 500.000 VND không?
Sources: AC-12 v1.3; Shipping API Contract v2.0
Options:
  A. total >= 500000
  B. total > 500000
Decision: Chờ Product Owner xác nhận
Owner: Product Owner
Status: OPEN
Impact: Test boundary, UI quote, checkout API
Next action: Chốt rule và cập nhật contract/acceptance criteria
```

Đây là ví dụ minh họa. Khi có quyết định, thay trạng thái bằng kết luận đã xác nhận, ghi rationale, ngày hiệu lực và các tài liệu được cập nhật.

## 13. Mẫu trao đổi và bug report

### 13.1. Mẫu yêu cầu bổ sung thông tin khi không tái hiện được

```text
Tiêu đề: Bổ sung thông tin để điều tra hiện tượng [mô tả ngắn]

Hiện tượng đã nhận:
- [Mô tả trung lập]
- Thời điểm: [timestamp + timezone]
- Mức ảnh hưởng được biết: [impact]

Đã kiểm tra:
- Build/môi trường: [version, environment]
- Điều kiện đã thử: [data, role, config]
- Kết quả: [chưa quan sát lại được / quan sát được ở điều kiện ...]

Thông tin cần bổ sung:
- [Request/transaction/correlation ID]
- [Các bước ngay trước hiện tượng]
- [Ảnh/video/log đã redacted nếu có]

Bước tiếp theo:
- [Người phụ trách]
- [Hướng điều tra]
- [Thời điểm cập nhật tiếp theo]
```

### 13.2. Mẫu ghi nhận requirement chưa thống nhất

```text
Tiêu đề: Cần xác nhận quy tắc [tên quy tắc]

Nguồn hiện có:
- [Requirement ID + version + section]
- [Contract/policy ID + version + section]

Điểm chưa thống nhất:
- [Cách hiểu A]
- [Cách hiểu B]

Ví dụ phân biệt:
- Input/condition: [...]
- Expected theo A: [...]
- Expected theo B: [...]

Tác động:
- [Test/API/UI/data/release risk]

Người cần quyết định:
- [Role/owner]

Quyết định cần có:
- [Câu hỏi cụ thể]
- [Mốc cần chốt nếu có]
```

### 13.3. Bug report khi đã tái hiện

Một bug report tốt nên có:

- Tiêu đề mô tả điều kiện và sai lệch.
- Build, môi trường và cấu hình.
- Tiền điều kiện và test data.
- Steps to reproduce rõ, đánh số.
- Expected result và nguồn oracle.
- Actual result và observation point.
- Tần suất/tỷ lệ tái hiện.
- Evidence đã redacted.
- Impact và phạm vi bị ảnh hưởng.
- Giới hạn hoặc giả thuyết chưa xác nhận.

Không nhồi root cause chưa được xác minh vào tiêu đề hoặc mô tả như sự thật.

## 14. Phối hợp giữa các vai trò

| Vai trò | Đóng góp chính khi không tái hiện được | Đóng góp khi requirement chưa rõ |
| --- | --- | --- |
| Tester/QA | Steps, data, expected/actual, evidence và tái hiện | Chỉ ra điểm mơ hồ, case biên và impact kiểm thử |
| Developer | Log/trace, code path, build và giả thuyết kỹ thuật | Nêu khả năng kỹ thuật và hệ quả của từng cách hiểu |
| Product owner/business owner | Xác nhận impact nghiệp vụ và ưu tiên | Chốt rule nghiệp vụ trong phạm vi thẩm quyền |
| Business analyst | Làm rõ workflow, thuật ngữ và traceability | Hợp nhất requirement, acceptance criteria và ngoại lệ |
| Architect/technical owner | Phân tích dependency, concurrency và contract | Chốt/đề xuất contract kỹ thuật theo governance |
| Operations/SRE | Log, metrics, incident timeline và môi trường | Làm rõ SLA, vận hành, khôi phục và quan sát |

### 14.1. Trao đổi dựa trên bằng chứng

Trong buổi triage:

1. Đọc lại hiện tượng và impact.
2. Xác nhận điều đã quan sát, điều chưa biết và giả thuyết.
3. Xem evidence theo timeline/correlation ID.
4. Chốt owner cho từng hướng điều tra.
5. Nếu requirement mơ hồ, xác định decision owner.
6. Ghi hành động, deadline và điều kiện đóng/mở lại.

### 14.2. Tránh đổ lỗi

Tránh các kết luận như:

- “Tester viết sai test.”
- “Developer làm hỏng.”
- “Người dùng thao tác sai.”
- “Môi trường lúc nào cũng lỗi.”

Thay vào đó, mô tả dữ kiện và câu hỏi cần giải quyết. Ví dụ: “Hiện tượng chưa tái hiện trong QA-2 với build 2.8.1; chưa có correlation ID từ lần production xảy ra. Cần log gateway và timestamp để đối chiếu.”

## 15. Ưu tiên và thời hạn điều tra

Không phải mọi lỗi không tái hiện được đều có cùng mức khẩn cấp. Ưu tiên dựa trên impact và rủi ro, không chỉ dựa trên khả năng tái hiện.

### 15.1. Yếu tố đánh giá

- Mức độ ảnh hưởng tới người dùng và nghiệp vụ.
- Số người/tenant/region bị ảnh hưởng.
- Có mất dữ liệu, giao dịch sai, rủi ro bảo mật hoặc tuân thủ không.
- Tần suất quan sát được và xu hướng tăng/giảm.
- Có workaround an toàn không.
- Có thể phát hiện bằng monitoring hay không.
- Khả năng xảy ra lại và chi phí nếu xảy ra.

### 15.2. Khi cần escalation

Chuyển ngay theo quy trình incident/security nếu có dấu hiệu:

- Truy cập trái phép hoặc lộ dữ liệu.
- Giao dịch tài chính trùng/sai hoặc mất dữ liệu.
- Nhiều người dùng bị ảnh hưởng hoặc dịch vụ ngừng hoạt động.
- Tính toàn vẹn dữ liệu bị đe dọa.
- Có nguy cơ ảnh hưởng an toàn hoặc nghĩa vụ tuân thủ.

Không chờ tái hiện được trên QA mới báo cáo sự cố production. Giữ evidence và tuân thủ quyền truy cập.

### 15.3. Time-box điều tra

Với lỗi khó tái hiện, thống nhất:

- Thời gian điều tra ban đầu.
- Hướng điều tra ưu tiên.
- Evidence cần thêm và người cung cấp.
- Mốc cập nhật tiếp theo.
- Điều kiện chuyển sang monitoring, blocked hoặc escalation.

Time-box giúp điều tra có nhịp và minh bạch; không phải lý do đóng một rủi ro nghiêm trọng khi chưa có phương án kiểm soát.

## 16. Sai lầm thường gặp

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Không tái hiện một lần rồi đóng ticket | Có thể bỏ sót lỗi gián đoạn hoặc production-only | Ghi phạm vi đã thử, impact và kế hoạch theo dõi |
| Yêu cầu người báo cáo “gửi thêm thông tin” chung chung | Không biết cần bổ sung gì | Hỏi timestamp, ID, bước trước lỗi và evidence cụ thể |
| Thay nhiều điều kiện cùng lúc | Không biết yếu tố nào ảnh hưởng | Thay từng biến có kiểm soát |
| Retry liên tục mà không lưu lần fail đầu | Mất evidence của failure | Ghi từng run, seed, timestamp và trace |
| Gọi hiện tượng là flaky ngay | Có thể bỏ qua defect thật | Phân biệt test instability, product intermittency và environment |
| Tự chọn cách hiểu requirement | Tạo oracle không được phê duyệt | Nêu options, impact và xin decision owner |
| Chọn tài liệu mới nhất mà không kiểm tra hiệu lực | Có thể dùng bản nháp hoặc nguồn sai thẩm quyền | Xác minh approval, owner và version |
| Sửa expected để test pass | Che giấu mâu thuẫn hoặc defect | Cập nhật test basis sau quyết định chính thức |
| Đổ lỗi cho người dùng/dev/tester | Giảm chất lượng phối hợp | Mô tả evidence, giả thuyết và bước tiếp theo |
| Chờ tái hiện mới escalation | Chậm xử lý rủi ro nghiêm trọng | Escalate theo impact dù chưa tái hiện |
| Không ghi decision log | Nhóm hiểu khác nhau ở lần sau | Lưu owner, rationale, version và ngày hiệu lực |

## 17. Bài tập vận dụng và đáp án tham khảo

### Bài tập 1 — Không tái hiện được

Người dùng báo một đơn bị hủy sau thanh toán. Tester thử trên QA nhiều lần nhưng không gặp.

**Câu hỏi:** Cần thu thập gì trước khi kết luận?

**Đáp án gợi ý:** Order/transaction ID được phép, timestamp và timezone, build, environment, payment status, callback history, state transitions, log/trace/correlation ID và các thao tác ngay trước đó. Kiểm tra impact tài chính và escalation nếu cần; không kết luận defect không tồn tại chỉ vì QA không tái hiện.

### Bài tập 2 — Lỗi gián đoạn

API đôi lúc timeout khi tải cao nhưng test đơn lẻ luôn pass.

**Câu hỏi:** Thiết kế hướng tái hiện thế nào?

**Đáp án gợi ý:** Ghi workload, concurrency, latency percentile, dependency, timeout/retry, build và resource metrics. Dùng môi trường performance được phép, workload có kiểm soát và correlation ID. Phân biệt timeout của client, service và provider.

### Bài tập 3 — Requirement mâu thuẫn

Acceptance criteria nói “từ 18 tuổi”, API contract nói “trên 18 tuổi”.

**Câu hỏi:** Expected result cho người đúng 18 tuổi là gì?

**Đáp án gợi ý:** Chưa thể chốt khi chưa xác định nguồn có thẩm quyền và version hiệu lực. Nêu hai cách hiểu, impact và ví dụ tại biên 18; xin product/business owner xác nhận, cập nhật requirement/contract và test basis.

### Bài tập 4 — Thiếu evidence

Bug report chỉ ghi “thỉnh thoảng không lưu được” và không có request ID.

**Câu hỏi:** Viết yêu cầu bổ sung thông tin cụ thể.

**Đáp án gợi ý:** Hỏi thời điểm, timezone, bước thao tác, loại dữ liệu, tài khoản/role đã redacted, build/client, môi trường, response/error, request/correlation ID và tần suất. Nêu rõ không gửi token/password hoặc dữ liệu nhạy cảm.

### Bài tập 5 — Phân loại trạng thái

Test thanh toán không thể chạy vì sandbox provider ngừng hoạt động.

**Câu hỏi:** Ghi fail hay blocked?

**Đáp án gợi ý:** Blocked nếu dependency không sẵn sàng khiến test chưa thực thi được. Ghi thời điểm, health/error và điều kiện cần để chạy lại. Nếu đã gửi request và quan sát actual sai theo contract thì mới đánh giá fail.

### Bài tập 6 — Giả thuyết và kết luận

Một callback lặp xuất hiện trong log và đơn chuyển PAID hai lần trong lịch sử audit.

**Câu hỏi:** Điều gì là observation, điều gì là hypothesis?

**Đáp án gợi ý:** Observation: có hai callback/log record và hai audit transition theo dữ liệu hiện có. Hypothesis: idempotency chưa được bảo đảm hoặc hai event có định danh khác nhau. Cần đối chiếu transaction reference, event ID, state history và contract trước khi xác nhận root cause.

### Bài tập 7 — Nguồn có hiệu lực

Tài liệu bản nháp mới hơn mâu thuẫn với acceptance criteria đã phê duyệt.

**Câu hỏi:** Có nên ưu tiên tài liệu mới hơn không?

**Đáp án gợi ý:** Không chỉ dựa vào ngày. Kiểm tra trạng thái phê duyệt, owner, version hiệu lực và quyết định thay đổi. Xin decision owner xác nhận rồi cập nhật nguồn chính thức.

### Bài tập 8 — Trao đổi không đổ lỗi

Developer nói “không thấy lỗi”, tester nói “chắc chắn có lỗi” nhưng không có evidence chung.

**Câu hỏi:** Người điều phối nên làm gì?

**Đáp án gợi ý:** Thống nhất hiện tượng, build, môi trường, dữ liệu và thời điểm; tách observation khỏi giả thuyết; liệt kê evidence còn thiếu; giao owner cho từng hướng; chốt mốc cập nhật. Không ép kết luận khi chưa đủ oracle/evidence.

## 18. Checklist xử lý không tái hiện được

### Tiếp nhận

- [ ] Mô tả hiện tượng và impact đã được ghi trung lập.
- [ ] Thời điểm, timezone và tần suất đã được hỏi.
- [ ] Build, môi trường, client và định danh request đã được thu thập nếu có.
- [ ] Evidence được bảo vệ và redacted phù hợp.
- [ ] Rủi ro nghiêm trọng đã được escalation đúng quy trình.

### Điều tra

- [ ] Tiền điều kiện, dữ liệu và state ban đầu đã được tái tạo gần nhất có thể.
- [ ] Các giả thuyết có bằng chứng và cách kiểm tra cụ thể.
- [ ] Thay đổi từng yếu tố có kiểm soát.
- [ ] Đã xem xét timing, concurrency, async và external dependency.
- [ ] Số lần thử, seed và kết quả từng lần được lưu.
- [ ] Giới hạn của môi trường và phép thử được ghi rõ.

### Kết luận và theo dõi

- [ ] Trạng thái ticket phản ánh đúng mức độ xác minh.
- [ ] “Cannot reproduce” không bị hiểu là “không có defect”.
- [ ] Owner, bước tiếp theo và mốc cập nhật đã rõ.
- [ ] Impact và rủi ro được xem xét trước khi đóng/monitor.

## 19. Checklist làm rõ requirement chưa thống nhất

- [ ] Đã trích dẫn nguồn, version, section và trạng thái phê duyệt.
- [ ] Đã mô tả rõ các cách hiểu đang mâu thuẫn.
- [ ] Đã đưa ví dụ tại biên hoặc ngoại lệ để làm rõ khác biệt.
- [ ] Đã xác định impact tới user, API, dữ liệu, test và release.
- [ ] Đã xác định decision owner theo governance.
- [ ] Assumption được đánh dấu là tạm thời, không ghi như decision.
- [ ] Quyết định có owner, rationale, ngày và version hiệu lực.
- [ ] Requirement/contract/test basis và test cases được cập nhật đồng bộ.
- [ ] Có traceability từ test tới quyết định đã xác nhận.

---

## Ghi nhớ

Không tái hiện được là trạng thái điều tra, không phải bằng chứng rằng defect không tồn tại. Hãy bảo toàn impact và evidence, thu thập build/môi trường/dữ liệu/thời điểm/correlation ID, lập giả thuyết có thể kiểm tra và thay đổi từng yếu tố có kiểm soát. Với lỗi gián đoạn, xem xét timing, concurrency, async và dependency; ghi mọi lần fail thay vì để retry che mất tín hiệu. Khi requirement mơ hồ hoặc mâu thuẫn, chưa có oracle đủ chắc để chốt pass/fail: trích dẫn nguồn và version, nêu các cách hiểu cùng impact, xin decision owner xác nhận rồi cập nhật requirement, contract và test basis. **Trao đổi tốt giúp cả nhóm phân biệt điều đã biết, điều đang giả định và quyết định còn cần có.**
