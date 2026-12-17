# Ghi lại quyết định kiến trúc cùng điều kiện áp dụng

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao cần ghi lại **quyết định kiến trúc** (Architecture Decision Record — ADR), phân biệt ADR với tài liệu mô tả hệ thống, ticket triển khai và hướng dẫn vận hành.
2. Viết một ADR ngắn gọn nhưng đủ bối cảnh, phương án, lý do, đánh đổi, hậu quả và **điều kiện áp dụng**.
3. Gắn quyết định với các ràng buộc thực tế của ứng dụng **Android/iOS**: SDK, quyền truy cập, vòng đời, lưu trữ ngoại tuyến, tác vụ nền, bảo mật và đa nền tảng.
4. Xác định bằng chứng, giả định, tiêu chí nghiệm thu, dấu hiệu cần đánh giá lại và cơ chế thay thế quyết định cũ.
5. Đánh giá một ADR đã có để biết có được dùng lại cho dự án/tính năng khác hay không.

**Bối cảnh module:** Phát triển ứng dụng di động yêu cầu thiết kế, kiểm thử và phát hành trên Android và iOS. Một lựa chọn như “dùng Flutter”, “lưu local trước khi gửi server” hoặc “lập lịch đồng bộ ở nền” ảnh hưởng đến trải nghiệm người dùng, tính đúng đắn của dữ liệu, SDK gốc, khả năng kiểm thử và chi phí bảo trì. Nếu chỉ ghi *đã chọn gì* mà không ghi *trong điều kiện nào*, đội phát triển rất dễ áp dụng quyết định ngoài phạm vi phù hợp.

## 1. Vì sao ghi lại quyết định kiến trúc?

Giả sử sáu tháng trước một nhóm chọn lưu công việc trên thiết bị rồi đồng bộ lên máy chủ. Thành viên mới hỏi:

- Vì sao màn hình không lấy danh sách trực tiếp từ API?
- Điều gì xảy ra nếu mất mạng sau khi người dùng bấm Lưu?
- Vì sao iOS không đồng bộ đúng mỗi năm phút?
- Khi cần thêm thông tin tài chính nhạy cảm, có thể giữ chiến lược lưu local như cũ không?
- Nếu backend không hỗ trợ chống gửi trùng, cách xử lý hiện tại còn an toàn không?

Mã nguồn cho thấy **hệ thống đang làm gì**, nhưng khó cho biết đầy đủ **bối cảnh và lập luận lúc quyết định**. Một ADR giữ lại các thông tin đó để người sau có thể kiểm tra, kế thừa hoặc thay đổi quyết định mà không phải phỏng đoán.

**ADR** là bản ghi cô đọng về một lựa chọn kiến trúc có ý nghĩa, thường được lưu cùng tài liệu/kho mã nguồn và có lịch sử thay đổi. Một ADR tốt trả lời:

> Trong bối cảnh và các ràng buộc cụ thể, nhóm chọn phương án nào, vì sao, chấp nhận hậu quả gì, và điều kiện nào khiến lựa chọn cần được kiểm tra lại?

Điều quan trọng là ADR phải cho phép người khác **kiểm chứng lập luận**, chứ không nhằm chứng minh rằng quyết định ban đầu luôn đúng.

### 1.1. Phân biệt các loại tài liệu

| Loại | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **ADR** | Vì sao chọn hướng kiến trúc này và khi nào nó còn phù hợp? | Chọn local database làm nguồn hiển thị cho tác vụ có thể làm offline |
| **Sơ đồ kiến trúc hiện hành** | Hệ thống đang có các thành phần và luồng nào? | Sơ đồ ViewModel → Repository → Local/Remote source |
| **Đặc tả yêu cầu** | Sản phẩm cần đáp ứng hành vi nào? | Người dùng được tạo bản nháp khi không có mạng |
| **Ticket/PR** | Công việc cụ thể nào được triển khai và bằng thay đổi gì? | Thêm bảng outbox và xử lý retry |
| **Runbook** | Khi có sự cố, cần thao tác vận hành ra sao? | Kiểm tra hàng đợi đồng bộ đang bị kẹt |
| **Hướng dẫn lập trình** | Mã mới phải tuân theo quy ước nào? | Không gọi HTTP trực tiếp từ màn hình |

Một ADR thường **liên kết** đến yêu cầu, sơ đồ, thử nghiệm và PR; không cần sao chép tất cả nội dung của những tài liệu này.

### 1.2. Khi nào đáng viết ADR?

Viết ADR cho lựa chọn có **tác động lâu dài**, **nhiều cách làm hợp lý**, hoặc **chi phí đổi hướng đáng kể**:

- Chọn Native, Kotlin Multiplatform (KMP), Flutter hay React Native cho một phần ứng dụng.
- Quy định nguồn chân lý (source of truth) cho dữ liệu offline.
- Thiết kế phiên đăng nhập và cách lưu thông tin bí mật.
- Phân chia trách nhiệm giữa repository, use case và adapter nền tảng.
- Chọn cơ chế đồng bộ, xử lý xung đột và retry có chống gửi trùng.
- Đặt ranh giới lưu dữ liệu trên thiết bị trước yêu cầu bảo vệ thông tin.
- Quyết định nào chịu rủi ro khó đảo ngược, đòi hỏi di trú dữ liệu hoặc thay nhiều SDK.

Không nhất thiết viết ADR cho màu nút, đổi tên biến hoặc một refactor nhỏ không làm thay đổi trách nhiệm và ràng buộc của hệ thống. Đối với lựa chọn còn mang tính thử nghiệm, có thể viết ADR ở trạng thái **Proposed** để ghi nhận phương án đang đánh giá.

## 2. Thành phần tối thiểu của một ADR có ích

Một ADR không cần quá dài; cần **đủ chỗ cho điều kiện áp dụng và căn cứ**.

| Trường | Nội dung cần trả lời | Ví dụ |
| --- | --- | --- |
| **ID và tiêu đề** | Quyết định nào, phạm vi gì? | ADR-007 — Ghi dữ liệu offline bằng local DB và outbox |
| **Trạng thái** | Đang đề xuất, được chấp nhận hay đã bị thay thế? | Accepted |
| **Ngày và người chịu trách nhiệm** | Ai/cơ chế nào phê duyệt, tại thời điểm nào? | Nhóm Mobile + Backend, ngày chấp nhận |
| **Bối cảnh** | Vấn đề, yêu cầu, giới hạn hiện hữu? | Mạng chập chờn, Android/iOS, không được mất bản nháp |
| **Phạm vi** | Quyết định áp dụng cho dữ liệu/tính năng nào? | Phiếu công việc và ghi chú tại hiện trường |
| **Điều kiện áp dụng** | Những giả định và tiền đề nào phải đúng? | Có local storage an toàn, backend hỗ trợ idempotency |
| **Phương án đã cân nhắc** | Những cách khả thi và lý do chọn/không chọn? | Online-only, network-first, offline-first |
| **Quyết định** | Cụ thể sẽ triển khai gì? | UI quan sát local DB; ghi dữ liệu + outbox trong transaction |
| **Đánh đổi và hậu quả** | Được gì, phải trả chi phí gì? | Dùng offline tốt hơn; tốn công đồng bộ, xung đột, di trú |
| **Kiểm chứng** | Đo hoặc test ra sao để biết phù hợp? | Kiểm thử mất mạng, tắt ứng dụng, gửi trùng |
| **Điều kiện xem xét lại** | Dấu hiệu nào làm lập luận mất hiệu lực? | Không còn cần offline hoặc backend đổi mô hình |
| **Liên kết** | Bằng chứng, thử nghiệm, hợp đồng API, PR liên quan? | Link spike, test plan, tài liệu SDK |

**Bối cảnh** nên nêu sự thật và mục tiêu; **quyết định** nên viết ở thì hiện tại với điều được chấp nhận; **hậu quả** nên trung thực về cả lợi ích lẫn chi phí.

Không có một mẫu ADR duy nhất bắt buộc. Đội có thể gộp hoặc tách trường, nhưng không nên bỏ mất ranh giới áp dụng và điều kiện khiến quyết định phải thay đổi.

## 3. Viết điều kiện áp dụng cụ thể, không chỉ ghi “phù hợp”

Đây là phần dễ thiếu nhất. Câu “chúng ta dùng offline-first vì UX tốt” chưa cho biết lúc nào chiến lược này **không còn đúng**.

Nên phân loại điều kiện:

| Nhóm điều kiện | Câu hỏi cần trả lời | Ví dụ trên mobile |
| --- | --- | --- |
| **Điều kiện nghiệp vụ** | Tính năng nào thực sự cần hành vi này? | Nhân viên phải ghi biên bản ở nơi không có mạng |
| **Điều kiện dữ liệu** | Loại dữ liệu nào được lưu và ai có thẩm quyền cuối cùng? | Bản nháp local; quyền truy cập do backend xác nhận |
| **Điều kiện kỹ thuật** | SDK, API, thư viện và backend phải đáp ứng gì? | Có giao dịch DB local, server hỗ trợ idempotency |
| **Điều kiện bảo mật/pháp lý** | Có được lưu dữ liệu trên thiết bị không, với cách bảo vệ nào? | Dữ liệu nhạy cảm phải tuân theo quy định lưu trữ và xóa |
| **Điều kiện vận hành** | Kết nối, dung lượng, chính sách nền có ràng buộc gì? | Không cam kết đồng bộ đúng phút khi app ở nền |
| **Điều kiện tổ chức** | Ai có kỹ năng và khả năng bảo trì? | Có người phụ trách adapter Android và iOS |
| **Điều kiện kinh tế** | Quy mô hay chi phí nào khiến thiết kế có ý nghĩa? | Chi phí đồng bộ và kiểm thử không vượt lợi ích offline |

Một điều kiện tốt nên **kiểm tra được**. Thay vì “thiết bị phải đủ mạnh”, ghi “trên nhóm thiết bị mục tiêu, thao tác lưu bản nháp phải đạt ngưỡng độ trễ đã được thống nhất trong kế hoạch kiểm thử”. Ngưỡng cụ thể phải được xác nhận theo sản phẩm.

### 3.1. Ba mức độ của điều kiện

- **Tiền điều kiện (precondition):** chưa thỏa thì không nên phê duyệt hoặc triển khai quyết định theo cách đã mô tả. Ví dụ backend chưa hỗ trợ idempotency, trong khi yêu cầu bắt buộc tránh tạo bản ghi trùng khi retry.
- **Giả định (assumption):** hiện được coi là đúng nhưng chưa đủ bằng chứng; cần chủ sở hữu và mốc kiểm tra. Ví dụ phần lớn người dùng chỉ làm việc offline dưới một ngày.
- **Giới hạn áp dụng (boundary):** cho biết quyết định chỉ áp dụng trong khu vực nào, không phải quy tắc toàn hệ thống. Ví dụ lưu local cho bản nháp phiếu việc, không dùng để quyết định quyền truy cập hoặc giao dịch tiền.

Có thể biểu diễn sự đánh giá lại như sau:

~~~mermaid
flowchart TD
    A["Xem ADR hiện hành"] --> B{"Tính năng mới nằm trong<br/>phạm vi đã ghi?"}
    B -- "Không" --> N["Tạo đánh giá / ADR mới"]
    B -- "Có" --> C{"Tiền điều kiện<br/>còn đúng?"}
    C -- "Không" --> R["Dừng áp dụng máy móc<br/>và đề xuất thay thế"]
    C -- "Có" --> D{"Giả định và rủi ro<br/>có thay đổi đáng kể?"}
    D -- "Có" --> V["Thu thập bằng chứng<br/>và xem xét lại ADR"]
    D -- "Không" --> E["Áp dụng quyết định<br/>và kiểm chứng theo tiêu chí"]
~~~

Ví dụ, nếu đội chọn KMP để chia sẻ logic nhưng một tính năng mới yêu cầu SDK iOS không có thư viện tương thích, quyết định “dùng chung tất cả mã tính năng” **không được tự động mở rộng** sang phần SDK này. Nhóm cần xem lại điều kiện và có thể thêm adapter Swift riêng.

## 4. Mẫu ADR dùng được trong dự án

Mẫu dưới đây có thể lưu thành một tệp Markdown theo quy ước của nhóm. Thông tin định danh, ngày và liên kết trong dự án thực phải lấy từ nguồn thật.

~~~markdown
# ADR-<ID>: <Tên quyết định ngắn, diễn đạt hành động>

- Trạng thái: Proposed | Accepted | Superseded | Rejected
- Ngày đề xuất: YYYY-MM-DD
- Ngày chấp nhận: YYYY-MM-DD (nếu có)
- Người đề xuất / người quyết định: <vai trò hoặc nhóm>
- Phạm vi: <ứng dụng, module, tính năng, nền tảng>
- Liên quan: <tài liệu yêu cầu, spike, PR, ADR khác>

## Bối cảnh và vấn đề
<Mục tiêu, hành vi người dùng, vấn đề cần giải quyết;
 các sự thật hiện có và ràng buộc đã kiểm chứng.>

## Điều kiện áp dụng
- Tiền điều kiện: <điều gì bắt buộc phải đúng?>
- Giả định: <điều gì chưa chắc đúng và ai xác minh?>
- Giới hạn: <áp dụng đến đâu, không áp dụng cho cái gì?>

## Các phương án
1. <Phương án A>: <lợi ích, giới hạn>
2. <Phương án B>: <lợi ích, giới hạn>
3. <Phương án C>: <lợi ích, giới hạn>

## Quyết định
<Chọn gì và triển khai ranh giới nào?>

## Lập luận và bằng chứng
<Yêu cầu, thí nghiệm, số đo, rủi ro và lý do loại phương án.>

## Hậu quả và đánh đổi
- Lợi ích: ...
- Chi phí: ...
- Rủi ro còn lại: ...
- Việc phải làm tiếp: ...

## Kiểm chứng và tiêu chí nghiệm thu
<Ca kiểm thử, chỉ số, giới hạn chấp nhận và người kiểm chứng.>

## Điều kiện xem xét lại / phương án thoát
<Khi nào quyết định mất hiệu lực? Ai đánh giá? Cách chuyển đổi?>

## Liên kết triển khai
<PR, sơ đồ, đặc tả API, hướng dẫn vận hành, dashboard...>
~~~

**Lưu ý:** Trong mẫu, phần **Proposed | Accepted | Superseded | Rejected** mô tả các giá trị có thể chọn, không phải nhập cả bốn vào một ADR thật. Trạng thái có thể bổ sung **Deprecated** hoặc **Under review** nếu nhóm định nghĩa rõ ý nghĩa. Không nên thay đổi quy tắc trạng thái tùy hứng giữa các tệp.

### 4.1. Phân biệt quyết định và bước triển khai

ADR ghi:

> Dùng local database làm nguồn dữ liệu màn hình cho ghi chú có thể tạo offline; mỗi thao tác ghi offline tạo bản ghi và lệnh outbox trong cùng giao dịch.

Ticket triển khai có thể ghi:

> Tạo bảng notes/outbox, migration, repository, test transaction và cơ chế retry.

Nếu ADR chứa toàn bộ chi tiết của từng class, từng trường DB và từng dòng cấu hình, nó dễ lỗi thời khi implementation thay đổi. ADR nên tập trung vào **ranh giới và các nguyên tắc được chấp nhận**, còn đặc tả kỹ thuật chi tiết và PR được liên kết từ đó.

## 5. ADR ví dụ hoàn chỉnh: lưu công việc offline trên Android/iOS

**Đây là tình huống giả định để học cách viết ADR.** ID, ngày, người quyết định, số liệu và tiêu chí dưới đây là mẫu minh họa, không khẳng định một sản phẩm có thật đã áp dụng.

### ADR-007 — Lưu bản nháp phiếu công việc cục bộ và đồng bộ qua outbox

| Trường | Giá trị ví dụ |
| --- | --- |
| ID | ADR-007 |
| Trạng thái | Accepted (*trong tình huống minh họa*) |
| Ngày ghi nhận | 2026-12-15 |
| Nhóm quyết định | Đại diện Mobile, Backend và Product |
| Phạm vi | Phiếu công việc và ghi chú do nhân viên hiện trường tạo trên Android/iOS |
| Không bao gồm | Dữ liệu tài chính nhạy cảm, quyết định phân quyền, các giao dịch phải xác nhận trực tuyến |

#### 5.1. Bối cảnh và vấn đề

Nhân viên làm việc tại khu vực có thể mất mạng nhiều lần trong ca. Người dùng cần tạo ghi chú, đóng ứng dụng rồi mở lại mà không mất nội dung. Phiếu được chia sẻ với người dùng khác sau khi đồng bộ. Việc gửi trùng có thể tạo bản ghi sai trong hệ thống.

Bốn yêu cầu:

1. Bản nháp **không mất sau khi ứng dụng đóng/mở lại** nếu lần lưu cục bộ đã được xác nhận và thiết bị vẫn hoạt động bình thường.
2. Khi không có kết nối, người dùng vẫn **tạo và xem lại** bản ghi được phép thao tác offline.
3. Khi gửi lại sau lỗi mạng, backend **không tạo bản ghi trùng** cho cùng ý định.
4. Ứng dụng báo đúng **“đã lưu trên thiết bị”**, **“chờ đồng bộ”** hoặc **“đã đồng bộ”**.

Android và iOS đều có giới hạn tác vụ nền và vòng đời ứng dụng riêng. Nhóm không thể giả định một timer ở ứng dụng đa nền tảng sẽ được hệ điều hành cho chạy chính xác theo chu kỳ.

#### 5.2. Các điều kiện áp dụng

**Tiền điều kiện bắt buộc:**

- Loại dữ liệu được phép lưu cục bộ theo chính sách bảo mật và yêu cầu sản phẩm; có cơ chế bảo vệ, xóa và phân vùng theo tài khoản phù hợp.
- Có kho lưu trữ bền vững hỗ trợ **giao dịch nguyên tử** cho bản ghi và lệnh chờ đồng bộ.
- Backend có hợp đồng **idempotency/deduplication** cho việc tạo ghi chú và cung cấp phản hồi đủ để đối chiếu kết quả.
- Có định nghĩa rõ **quy tắc giải quyết xung đột**, nhất là khi nhiều thiết bị sửa cùng phiếu.
- Nhóm mobile và backend đồng thuận về **mã định danh, revision, lỗi và trạng thái đồng bộ**.

**Giả định cần xác minh:**

- Kích thước dữ liệu offline nằm trong ngân sách dung lượng thiết bị do sản phẩm quy định.
- Người dùng có cơ hội kết nối lại đủ thường xuyên cho nhu cầu nghiệp vụ; **không có cam kết chạy đúng giờ khi app đang ở nền**.
- Thiết bị mục tiêu hỗ trợ phương án lưu trữ đã chọn và có đủ hiệu năng để ghi dữ liệu trong giới hạn UX.
- Có thời gian và nhân sự bảo trì migration, retry và kiểm thử riêng Android/iOS.

**Giới hạn áp dụng:**

- Dùng local DB làm nguồn quan sát cho **bản nháp/danh sách công việc được phép offline**.
- Máy chủ vẫn có thẩm quyền cuối cùng về **quyền truy cập**, **trạng thái đã chấp nhận toàn hệ thống** và những quy tắc yêu cầu xác nhận tập trung.
- Không áp dụng cơ chế ghi offline như một bảo đảm cho **chuyển tiền, duyệt thanh toán hay tác vụ bắt buộc xác nhận tức thời**.
- Không lưu mã truy cập/tokens bí mật trong bảng ghi chú hoặc phát ra log analytics.

Nếu một tiền điều kiện chưa đạt, trạng thái mẫu **Accepted** không tự làm implementation trở nên an toàn. Với dự án thật, quyết định phải được giữ ở **Proposed** hoặc giới hạn tính năng cho đến khi điều kiện được kiểm chứng.

#### 5.3. Các phương án được cân nhắc

| Phương án | Lợi ích | Hạn chế |
| --- | --- | --- |
| **A. Online-only**: gửi trực tiếp API khi lưu | Ít logic đồng bộ; backend quyết định ngay | Không tạo được bản ghi khi mất mạng; khó đáp ứng yêu cầu hiện trường |
| **B. Cache đọc, ghi online** | Xem được dữ liệu cũ; đơn giản hơn offline-first | Không đáp ứng yêu cầu tạo ghi chú offline |
| **C. Local-first + outbox** | Lưu được khi mất mạng, hiển thị ngay, phục hồi qua restart | Phải xử lý transaction, idempotency, xung đột, migration và đồng bộ |

**Quyết định: Chọn C** cho phạm vi ghi chú được phép dùng ngoại tuyến.

#### 5.4. Thiết kế đã chọn

1. UI quan sát dữ liệu từ **local database** qua repository. Remote fetch cập nhật local thay vì ghi thẳng vào trạng thái màn hình theo đường riêng.
2. Khi người dùng tạo ghi chú, repository ghi **ghi chú + lệnh outbox** trong cùng transaction local. Chỉ trả thành công sau khi commit.
3. Mỗi lệnh outbox có **request_id ổn định**; retry cùng ý định dùng lại request_id đó.
4. Backend xử lý trùng lặp theo hợp đồng API và trả thông tin đối chiếu; repository cập nhật trạng thái **SYNCED** khi đã nhận và xử lý phản hồi có thẩm quyền.
5. Trên Android, bộ lập lịch phù hợp (ví dụ WorkManager cho công việc đủ điều kiện) kích hoạt đồng bộ khi hệ thống cho phép. Trên iOS, dùng API nền tương ứng khi phù hợp loại tác vụ; khi app đang mở có thể chủ động đồng bộ. **Không cam kết lịch nền chính xác**.
6. Khi đăng xuất/chuyển tài khoản, dừng tác vụ của phiên cũ và cô lập/xử lý cache, outbox theo chính sách quyền sở hữu và bảo mật dữ liệu.

Sơ đồ quyết định:

~~~mermaid
flowchart LR
    UI["UI Android / iOS"] --> VM["ViewModel / Presentation"]
    VM --> UC["Use case tạo ghi chú"]
    UC --> R["Repository"]
    R --> TX["Local DB + Outbox<br/>cùng transaction"]
    TX --> VIEW["Luồng dữ liệu quan sát"]
    VIEW --> VM
    S["Scheduler theo OS<br/>hoặc foreground"] --> SY["Sync Coordinator"]
    SY --> TX
    SY --> API["Backend<br/>idempotency + revision"]
    API --> SY
    SY --> R
~~~

Dòng từ coordinator về repository biểu thị phần cập nhật kết quả đồng bộ. Implementation có thể thay đổi cách chia lớp, miễn vẫn giữ các bảo đảm của quyết định.

#### 5.5. Lập luận và đánh đổi

**Lợi ích:** thao tác người dùng không phụ thuộc kết nối tức thời; dữ liệu đã commit được mở lại; giao diện có một đường đọc nhất quán; retry có cơ sở tránh trùng khi backend phối hợp.

**Chi phí:** cần database local, di trú schema, mã outbox, đồng bộ, xử lý phiên và nhiều ca kiểm thử lỗi mạng; phải thiết kế cách hiển thị xung đột và bản ghi chưa gửi.

**Rủi ro còn lại:** thiết bị có thể bị hỏng hoặc ứng dụng bị gỡ trước khi đồng bộ; dữ liệu chỉ lưu local có thể mất cùng thiết bị. Không diễn đạt “đã lưu local” thành “đã sao lưu đám mây”.

#### 5.6. Tiêu chí kiểm chứng

| Kiểm chứng | Điều kiện đạt |
| --- | --- |
| Lưu khi offline | Sau commit, ghi chú xuất hiện trong local; đóng/mở ứng dụng vẫn đọc được |
| Lỗi lưu local | Nếu transaction thất bại, không báo đã lưu và không để lại bản ghi/outbox nửa vời |
| Mất phản hồi sau khi server đã ghi | Gửi lại với cùng request_id không tạo bản ghi trùng |
| Hết phiên/không có quyền | Không retry vô hạn; không dùng token sai tài khoản; dữ liệu tạm được xử lý theo chính sách |
| Xung đột chỉnh sửa | Không âm thầm mất dữ liệu; xử lý theo revision hoặc quy tắc đã chấp nhận |
| OS trì hoãn tác vụ nền | Ghi chú vẫn nằm trong local và trạng thái chờ được trình bày chính xác |
| Chuyển tài khoản | Tài khoản B không đọc hoặc gửi dữ liệu của tài khoản A |
| Nâng cấp ứng dụng | Migration giữ dữ liệu và outbox theo phiên bản schema đã hỗ trợ |

Với dự án thật cần bổ sung **thiết bị/phiên bản mục tiêu, số lượng ca chạy, ngưỡng độ trễ và chủ sở hữu kiểm thử**. Tất cả các chỉ tiêu định lượng phải được thống nhất trước khi dùng làm chuẩn nghiệm thu.

#### 5.7. Điều kiện xem xét lại

ADR cần được xem xét lại khi:

- Sản phẩm **không còn yêu cầu tạo dữ liệu offline** hoặc chuyển sang loại dữ liệu không được phép lưu trên máy.
- Backend thay đổi cách xác nhận dữ liệu, bỏ hỗ trợ idempotency hoặc đổi mô hình phân quyền.
- Chi phí lưu local, migration, conflict resolution và vận hành vượt đáng kể lợi ích thực tế.
- SDK hệ điều hành, chính sách nền hoặc thư viện không còn đáp ứng các giả định đã kiểm chứng.
- Đội phát hiện rủi ro dữ liệu khách hàng hoặc chuyển tài khoản mà chiến lược hiện tại không giải quyết được.

**Phương án thoát:** đánh giá một ADR thay thế, xây kế hoạch migration/outbox pending, chọn thời điểm chuyển đổi và xác minh rằng dữ liệu người dùng không mất khi nâng cấp. Không xóa lịch sử ADR-007; liên kết tới quyết định thay thế.

## 6. Một ví dụ khác: chọn chia sẻ mã với UI native

Quyết định chọn framework không nên ghi kiểu:

> Dùng KMP vì viết một lần chạy cả Android và iOS.

Câu này thiếu phạm vi: Kotlin Multiplatform **có thể chia sẻ logic**; không bắt buộc giao diện phải chia sẻ. Nó cũng thiếu điều kiện về năng lực đội ngũ, thư viện và mục tiêu UX.

Một ADR tóm tắt hợp lý hơn:

### ADR-012 — Chia sẻ domain/use case bằng KMP, giữ UI theo nền tảng

**Bối cảnh:** Nhóm đã có ứng dụng Android Kotlin và iOS Swift; cần đồng nhất quy tắc xử lý nghiệp vụ nhưng vẫn giữ các màn hình theo quy ước Android/iOS.

**Phạm vi:** module định dạng dữ liệu, xác thực nghiệp vụ, quy tắc đồng bộ. **Không quyết định** toàn bộ UI hoặc mọi truy cập SDK gốc phải viết bằng Kotlin.

**Điều kiện áp dụng:**

- Nhóm có năng lực Kotlin, Swift và quy trình build/test được cả hai nền tảng.
- Các thư viện trong phần mã chia sẻ hỗ trợ mục tiêu Android/iOS và tích hợp Swift được kiểm chứng bằng prototype.
- Giao diện native vẫn được bảo trì, không có yêu cầu kinh doanh bắt buộc UI dùng chung 100%.
- Với tính năng cần API chỉ có ở một OS, được phép dùng adapter riêng, không phá hợp đồng nghiệp vụ.

**Các phương án:** (A) hai codebase native độc lập; (B) KMP chia sẻ logic + native UI; (C) viết lại với Flutter hoặc React Native; (D) KMP + Compose Multiplatform chia sẻ thêm UI.

**Lựa chọn minh họa:** B, vì giảm trùng lặp quy tắc mà không cần thay giao diện hiện có.

**Đánh đổi:** thêm công sức tích hợp Kotlin/Swift, build và kiểm thử liên nền tảng; cần quy ước phân chia common/platform code.

**Bằng chứng cần có trước khi Accept:** prototype một luồng nghiệp vụ với lỗi thật, dữ liệu bất đồng bộ, gọi từ Swift, chạy CI Android/iOS và đo công sức triển khai.

**Điều kiện xét lại:** nhóm đổi kỹ năng, hầu hết màn hình được viết lại, thư viện quan trọng không hỗ trợ mục tiêu hoặc chi phí biên dịch/tích hợp vượt lợi ích dùng chung. Khi ấy đánh giá tăng hoặc giảm tỷ lệ code chia sẻ.

### 6.1. Vì sao ADR-007 và ADR-012 là hai quyết định khác nhau?

- ADR-007 định nghĩa **tính nhất quán và hành vi dữ liệu offline**.
- ADR-012 định nghĩa **ranh giới chia sẻ mã giữa hai nền tảng**.

Một đội có thể dùng Flutter và vẫn áp dụng chiến lược dữ liệu từ ADR-007, hoặc dùng KMP nhưng chọn chiến lược dữ liệu khác vì yêu cầu nghiệp vụ khác. **Không gộp các quyết định độc lập thành một ADR quá rộng**; gộp sẽ khiến không rõ phần nào cần thay khi điều kiện đổi.

## 7. So sánh phương án và ghi nhận bằng chứng có chất lượng

ADR không phải nơi viết “phương án được chọn luôn tốt hơn mọi phương án khác”. Khi đánh giá nhiều lựa chọn, hãy làm rõ **tiêu chí nào quan trọng đối với quyết định này**.

Ví dụ so sánh ba chiến lược cho tính năng tạo ghi chú offline:

| Tiêu chí | Online-only | Cache đọc + ghi online | Local-first + outbox |
| --- | --- | --- | --- |
| Tạo ghi chú khi mất mạng | Không | Không | Có, nếu local storage khả dụng |
| Tính đơn giản ban đầu | Cao | Trung bình | Thấp hơn do thêm đồng bộ |
| Phục hồi bản ghi đã lưu sau restart | Phụ thuộc server/phiên | Với cache đọc | Có thể đạt sau commit local |
| Xử lý xung đột khi nhiều thiết bị cập nhật | Chủ yếu ở backend | Chủ yếu ở backend | Phải thiết kế cả client và backend |
| Xử lý gửi trùng khi retry ghi offline | Ít tình huống hơn | Ít tình huống hơn | Bắt buộc phối hợp idempotency |
| Phù hợp yêu cầu hoạt động offline khi ghi | Không | Không | Có điều kiện |

Bảng thể hiện **đặc tính kiến trúc định tính**, không phải benchmark về thời gian, pin hoặc tốc độ của một sản phẩm cụ thể.

Nếu dùng điểm số và trọng số, phải ghi rõ:

- Tiêu chí, thang điểm, trọng số và **ai xác lập**.
- Dữ liệu đo từ prototype hay **giả định**.
- Ràng buộc bắt buộc nào không thể “bù điểm” bằng ưu điểm khác.
- Rủi ro còn chưa có câu trả lời và kế hoạch xác minh.

Ví dụ, phương án có điểm tổng cao nhưng **không đáp ứng yêu cầu pháp lý** không trở thành hợp lệ chỉ nhờ điểm UX tốt. Điểm số là công cụ làm rõ lập luận, không thay thế điều kiện chấp nhận.

### 7.1. Ghi tách sự thật, giả định và ý kiến

So sánh:

**Chưa tốt:**

> Flutter luôn nhanh hơn Native và giúp tiết kiệm 50% chi phí.

**Tốt hơn:**

> Đối với 10 màn hình biểu mẫu tương đồng đã thử nghiệm, đội mất ít thời gian viết UI lặp lại hơn khi dùng Flutter (ghi rõ phép đo nội bộ). Chưa đánh giá đầy đủ camera nâng cao và lịch nền; các phần này cần proof of concept trên Android/iOS. Quyết định chỉ áp dụng cho tính năng thuộc nhóm đã kiểm chứng.

Câu thứ hai có phạm vi bằng chứng và ghi rõ phần chưa biết. Không tự suy diễn từ một demo nhỏ thành cam kết cho toàn bộ ứng dụng.

### 7.2. Dùng bằng chứng có thể tái kiểm tra

Bằng chứng có thể là:

1. Yêu cầu sản phẩm đã được chấp nhận và mức ưu tiên của chúng.
2. Prototype có mã nguồn, dữ liệu đầu vào, phiên bản SDK và thiết bị thử nghiệm.
3. Test về mất kết nối, tác vụ nền, cấp/rút quyền, vòng đời và bảo mật.
4. Hợp đồng backend về phân quyền, idempotency, dữ liệu và versioning.
5. Số liệu vận hành thực tế: crash, thời gian đồng bộ, lỗi xung đột, chi phí bảo trì.
6. Kết quả nghiên cứu người dùng và kiểm thử khả năng tiếp cận khi quyết định liên quan UI.

**Không có đủ dữ liệu** thì ADR vẫn có thể tồn tại ở trạng thái Proposed, kèm người phụ trách thu thập bằng chứng và tiêu chí đưa ra quyết định. Việc trì hoãn Accept một quyết định quan trọng đôi khi rẻ hơn xây cả hệ thống trên một giả định chưa được kiểm tra.

## 8. Gắn quyết định với Android và iOS một cách chính xác

Một ADR liên quan di động cần làm rõ phần **dùng chung** và phần **do nền tảng quyết định**.

| Chủ đề | Điều cần ghi trong ADR | Ví dụ điều kiện xem xét lại |
| --- | --- | --- |
| **SDK/API gốc** | API cần dùng, adapter, phiên bản nền tảng mục tiêu và chức năng dự phòng | API bị thay đổi/không khả dụng trên tập thiết bị mục tiêu |
| **Vòng đời** | Trạng thái nào phải tồn tại khi app bị dừng hoặc tái tạo | Dữ liệu bị mất khi đổi ứng dụng, rotate hoặc bị hệ thống kết thúc |
| **Quyền truy cập** | Khi nào xin quyền, phương án nếu bị từ chối/rút quyền | Thay đổi chính sách quyền, người dùng có tỷ lệ từ chối cao |
| **Lưu ngoại tuyến** | Nguồn chân lý cho UI, vùng dữ liệu cho phép lưu, thời gian lưu, migration | Dữ liệu nhạy cảm mới hoặc yêu cầu xóa theo tổ chức |
| **Tác vụ nền** | Công việc cần bền vững, điều kiện mạng/pin, retry, giới hạn OS | Tác vụ đòi SLA chính xác không được OS bảo đảm |
| **Đăng nhập/khóa bí mật** | Cách dùng hệ thống bảo mật của từng OS và phạm vi phiên | Đổi chuẩn xác thực, xuất hiện rủi ro mới |
| **Đa nền tảng** | Mức chia sẻ code UI/domain, chỗ cho platform-specific implementation | Thư viện không hỗ trợ API hoặc hiệu năng/UX không đáp ứng |
| **Phát hành** | Ràng buộc ký app, tương thích schema và rollback | Quy trình cập nhật khiến dữ liệu bản cũ không đọc được |

### 8.1. Không ghi một “bảo đảm” mà hệ điều hành không cấp

Ví dụ sai trong ADR:

> Dùng background scheduler để đồng bộ chính xác 5 phút/lần ngay cả khi ứng dụng bị đóng.

Điều này không phù hợp với cách hệ điều hành di động thông thường quyết định việc chạy nền. Android có cơ chế như **WorkManager** cho công việc có thể trì hoãn; iOS có các cơ chế như **BackgroundTasks**, và lịch chạy còn phụ thuộc chính sách hệ thống, điều kiện thiết bị, loại tác vụ.

Cách ghi hữu ích hơn:

> Khi có mạng và phiên hợp lệ, ứng dụng thực hiện đồng bộ trong phiên hoạt động; ngoài ra đăng ký công việc nền theo API được OS hỗ trợ. Thời điểm chạy nền không có bảo đảm chính xác. Bản ghi chưa gửi tiếp tục tồn tại trong local outbox, có trạng thái và cơ chế thử lại.

Nếu sản phẩm cần thời hạn bắt buộc, nhóm phải phân tích lại **thiết kế nghiệp vụ và API hệ thống** trước khi Accept ADR. Một framework dùng chung UI không làm mất những giới hạn của OS.

### 8.2. Bảo mật là điều kiện áp dụng, không phải phụ lục trang trí

Ví dụ một ADR “cache dữ liệu của mọi người dùng trong SQLite” phải trả lời:

- Dữ liệu nào cần bảo vệ khi thiết bị bị mất hoặc dùng chung?
- Khi A đăng xuất và B đăng nhập, cache/outbox cũ được cô lập hoặc xóa bằng cách nào?
- Ai có thẩm quyền quyết định user còn được xem dữ liệu này?
- Những dữ liệu nào bị cấm đưa vào log, analytics và sao lưu tự động?
- Khi cần xóa dữ liệu theo chính sách, xóa từ đâu và kiểm chứng thế nào?

Không nên Accept quyết định lưu dữ liệu nhạy cảm chỉ dựa trên lý do “offline nhanh hơn”. Trên Android và iOS, cách sử dụng Keystore, Keychain và lưu tệp mã hóa là các vấn đề triển khai cần xem xét theo loại dữ liệu và mô hình đe dọa. Cách cài thư viện không tự quyết định toàn bộ chính sách bảo mật.

## 9. Trạng thái và vòng đời ADR

ADR phải giữ được **lịch sử quyết định**, vì hệ thống luôn thay đổi.

~~~mermaid
flowchart LR
    P["Proposed<br/>đang đánh giá"] --> A["Accepted<br/>được chấp nhận"]
    P --> J["Rejected<br/>không chọn"]
    A --> R["Under review<br/>xem xét lại"]
    R --> A
    R --> S["Superseded<br/>có ADR thay thế"]
    A --> S
    S --> N["ADR mới<br/>liên kết thay thế"]
~~~

Đây là **quy ước minh họa**, đội có thể dùng ít trạng thái hơn. Trạng thái Accepted thể hiện **quyết định đã được phê duyệt**, không khẳng định triển khai đã hoàn tất hoặc các tiêu chí đã đạt. Trạng thái Superseded cho biết **không còn là lựa chọn hiện hành** ở phạm vi đã thay thế.

### 9.1. Nguyên tắc sửa ADR

- **Sửa lỗi chính tả, liên kết, dữ kiện trình bày:** có thể sửa ngay, giữ lịch sử commit.
- **Làm rõ một điều kiện đã được chấp nhận nhưng diễn đạt thiếu:** chỉnh với người có thẩm quyền và ghi rõ thay đổi có ý nghĩa.
- **Đổi chính phương án, hậu quả hoặc phạm vi:** ưu tiên tạo ADR mới, ghi ADR cũ đã bị thay thế và nối liên kết hai chiều.
- **Thực thi lệch quyết định:** hoặc sửa implementation, hoặc đề xuất ADR thay thế; không âm thầm thay lịch sử để khớp mã đang chạy.

Một ADR có trạng thái **Accepted nhưng chưa triển khai** cần liên kết tới kế hoạch/ticket và thể hiện trạng thái triển khai ở nơi phù hợp. Không dùng trường status để trộn lẫn “đã quyết định” với “đã deploy”.

### 9.2. Khi nào chủ động xem xét lại?

Có thể đặt mốc review theo **sự kiện**:

- Nâng major SDK hoặc thay cơ chế cấp quyền.
- Đổi backend contract, xác thực, dữ liệu hoặc logic đồng bộ.
- Bắt đầu hỗ trợ thiết bị/OS có khả năng khác.
- Phát sinh lỗi mất dữ liệu, an toàn hoặc tỷ lệ xung đột vượt ngưỡng.
- Bổ sung yêu cầu offline, real-time, tính năng nhạy cảm hoặc quy mô dùng mới.
- Prototype/bài đo mới cho thấy giả định ban đầu không còn đúng.

Đối với quyết định nhiều rủi ro, thêm ngày xem xét định kỳ là có ích; song **ngày lịch không thay thế các trigger kỹ thuật và nghiệp vụ**.

## 10. Quy trình cộng tác: từ đề xuất đến triển khai

Một quy trình nhẹ cho nhóm mobile/backend:

1. **Xác định vấn đề:** viết câu hỏi kiến trúc và hậu quả nếu chọn sai. Ví dụ “làm sao lưu bản nháp khi offline mà không tạo dữ liệu trùng khi gửi lại?”.
2. **Thu thập ràng buộc:** Android/iOS mục tiêu, bảo mật, backend, offline, giới hạn background task, nhu cầu UX và năng lực nhóm.
3. **Liệt kê phương án hợp lý:** ít nhất lựa chọn chính và phương án thay thế thực sự có thể làm được. Ghi lý do loại.
4. **Đưa điều kiện áp dụng vào bản Proposed:** tiền điều kiện, giả định, ranh giới và tình huống không áp dụng.
5. **Chạy thử phần rủi ro nhất:** ví dụ transaction local + outbox, retry sau timeout, Swift gọi module KMP, chuyển phiên giữa OS và trình duyệt.
6. **Chấp nhận hoặc từ chối với người quyết định rõ ràng:** ghi ngày, kết quả và các việc cần làm trước release.
7. **Gắn vào công việc triển khai:** link ADR trong PR/ticket, test contract, log các sai lệch có ý nghĩa.
8. **Giám sát và xem xét lại khi trigger xuất hiện:** đo lỗi thực tế, cập nhật bằng ADR mới khi phạm vi hay quyết định đổi.

~~~mermaid
sequenceDiagram
    participant PO as Product
    participant MOB as Mobile Android/iOS
    participant BE as Backend
    participant REV as Reviewer/nhóm quyết định
    PO->>MOB: Nêu yêu cầu và giới hạn nghiệp vụ
    MOB->>BE: Làm rõ hợp đồng dữ liệu, xác thực
    MOB->>REV: ADR Proposed + phương án + điều kiện
    REV->>MOB: Yêu cầu kiểm chứng rủi ro cao
    MOB->>BE: Prototype / test tích hợp
    BE-->>MOB: Bằng chứng API và dữ liệu
    MOB->>REV: Kết quả đo, hậu quả, kế hoạch test
    REV-->>MOB: Accepted hoặc Rejected
    MOB->>REV: PR triển khai liên kết ADR
~~~

Người phê duyệt có thể là tech lead hoặc nhóm kiến trúc tùy quy mô. Không cần cuộc họp lớn cho mọi ADR; cần người chịu trách nhiệm và chứng cứ đủ để các bên bị ảnh hưởng hiểu quyết định.

### 10.1. Nơi lưu ADR

Trong dự án có kho mã nguồn, lưu ADR dưới dạng Markdown ở thư mục tài liệu do đội chọn, đặt tên ổn định như:

~~~text
docs/adr/
  0007-local-notes-outbox.md
  0012-kmp-shared-domain-native-ui.md
~~~

Đây là **minh họa về quy ước đặt tên**, không phải yêu cầu tạo tệp trong bài học hiện tại. Có thể dùng kho tài liệu tập trung nếu nhiều repository dùng chung một quyết định; điều quan trọng là **dễ tìm, có lịch sử, có đường dẫn từ mã/ticket và không có hai bản “hiện hành” mâu thuẫn**.

Một PR thực hiện thay đổi quan trọng nên liên kết ID ADR và nêu nó **tuân theo, mở rộng phạm vi hay thay thế** quyết định nào.

## 11. Kiểm tra ADR bằng câu hỏi của người kế nhiệm

Hãy giả định một lập trình viên Android hoặc iOS mới nhận việc mà chưa gặp người viết ADR. Người này cần trả lời được:

1. Vấn đề nào khiến phải ra quyết định?
2. Có ít nhất một phương án khác khả thi không? Vì sao không chọn?
3. Quyết định có áp dụng cho tính năng đang làm không?
4. Tiền điều kiện nào cần kiểm tra trước khi dùng?
5. Thông tin nào là **sự thật đã xác minh** và thông tin nào chỉ là giả định?
6. Nếu một tiền điều kiện sai, nên dừng, thử nghiệm, hay tạo ADR thay thế?
7. Quyết định ảnh hưởng những phần riêng Android và iOS nào?
8. Chỉ số/test nào cho biết implementation đạt mong đợi?
9. Hậu quả bất lợi nào nhóm đã chấp nhận?
10. Ai có thể làm rõ hoặc phê duyệt thay đổi tiếp theo?

Nếu ADR không trả lời được những câu này, nó có thể **quá sơ sài** dù có đúng cấu trúc. Nếu phải đọc 30 trang mới tìm được quyết định, nó có thể **quá dài** và nên chuyển phần chi tiết sang tài liệu liên kết.

### 11.1. Checklist review nhanh

| Kiểm tra | Dấu hiệu đạt |
| --- | --- |
| Một quyết định có phạm vi rõ | Tiêu đề có hành động, module/tính năng được nêu |
| Có lý do cụ thể | Nêu yêu cầu, ràng buộc và hệ quả nếu không giải quyết |
| Có phương án đối chiếu | Có ít nhất một lựa chọn khác được cân nhắc nghiêm túc |
| Điều kiện áp dụng kiểm tra được | Tiền điều kiện, giả định và giới hạn không quá chung |
| Không hứa quá SDK/OS | Không cam kết chạy nền chính xác hoặc quyền luôn được cấp |
| Hậu quả trung thực | Ghi cả chi phí migration, bảo trì, test, giới hạn |
| Có tiêu chí nghiệm thu | Có các ca lỗi khó và hành vi trên Android/iOS |
| Có trigger xem lại | Nêu thay đổi nào khiến lập luận mất hiệu lực |
| Trạng thái và nguồn sự thật rõ | Ai phê duyệt, ngày nào, link evidence ở đâu |
| Giữ lịch sử thay đổi | Quyết định thay thế tham chiếu ADR cũ |

## 12. Sai lầm thường gặp

**Sai lầm 1: ADR chỉ ghi công nghệ được chọn.** “Chọn Flutter vì nhanh” không chỉ ra nhanh ở khâu nào, thiết bị nào, phần native nào còn phải viết. Bổ sung phạm vi, phương án và bằng chứng.

**Sai lầm 2: Điều kiện áp dụng quá mơ hồ.** “Dùng khi hệ thống lớn” không hữu ích bằng “dùng khi có dữ liệu ghi offline cần tồn tại qua restart và backend hỗ trợ idempotency”.

**Sai lầm 3: Không tách sự thật và giả định.** Nếu “người dùng hiếm khi offline quá 30 phút” chỉ là phỏng đoán, cần ghi rõ là giả định và giao người xác minh.

**Sai lầm 4: Chỉ ghi ưu điểm của phương án đã chọn.** Khi chi phí đồng bộ tăng hoặc SDK đổi, nhóm không biết rủi ro nào đã từng được chấp nhận.

**Sai lầm 5: Một ADR ôm toàn bộ ứng dụng.** Chọn framework, chọn database, chính sách cache và xác thực là những quyết định có thể thay đổi độc lập. Nên tách khi ranh giới và điều kiện áp dụng khác nhau.

**Sai lầm 6: Xem Accepted như chân lý vĩnh viễn.** ADR có hiệu lực trong bối cảnh được mô tả. Khi điều kiện đổi, hãy xem lại và thay bằng quyết định có bằng chứng mới.

**Sai lầm 7: Thay đổi ADR cũ để che giấu lý do trước đây.** Làm mất lịch sử học hỏi. Với thay đổi nội dung trọng yếu, giữ ADR cũ và thêm bản thay thế có liên kết.

**Sai lầm 8: Quên Android và iOS khác nhau.** Mã dùng chung không xóa sự khác biệt về permissions, key storage, vòng đời, đồng bộ nền và phát hành; ADR phải mô tả phần platform-specific nếu ảnh hưởng quyết định.

**Sai lầm 9: Quyết định không có cách kiểm chứng.** Một câu “thiết kế phải ổn định” rất khó review. Thay bằng các ca cụ thể như mất mạng sau commit, đổi tài khoản, server đã ghi nhưng phản hồi bị mất.

**Sai lầm 10: Bản ghi nằm ngoài luồng code review.** Người triển khai không biết quyết định hiện hành. Đặt đường dẫn ADR vào PR, hướng dẫn module và nơi tìm kiếm chung.

## 13. Bài tập thực hành: viết và đánh giá một ADR

### 13.1. Đề bài

Một nhóm 4 lập trình viên phát triển ứng dụng kiểm kê tài sản cho Android và iOS. Ứng dụng cho phép nhân viên:

- Quét mã QR để tra cứu tài sản.
- Ghi tình trạng tài sản, lưu ảnh minh chứng.
- Làm việc trong kho có thể mất mạng vài giờ.
- Gửi kết quả kiểm kê lên máy chủ khi kết nối trở lại.
- Đăng nhập theo tài khoản tổ chức; không được cho người dùng B xem dữ liệu riêng của A trên cùng thiết bị.

Nhóm hiện có ứng dụng Android viết Kotlin và iOS viết Swift. Một đề xuất là “chuyển hết sang Flutter để có 100% mã chung”; đề xuất khác là “giữ hai app native và thêm lớp dữ liệu/đồng bộ dùng chung nếu cần”. Quản lý còn yêu cầu “mọi báo cáo được đồng bộ đúng mỗi 5 phút, kể cả khi ứng dụng đóng”.

**Hãy viết một ADR Proposed** dài khoảng 1–2 trang cho **một** trong hai quyết định dưới đây:

- Quyết định A: lựa chọn mức chia sẻ mã Android/iOS.
- Quyết định B: thiết kế lưu offline và gửi dữ liệu kiểm kê.

Trong ADR, nêu rõ bối cảnh, tối thiểu hai phương án, lựa chọn tạm thời, **ít nhất ba tiền điều kiện/giả định**, giới hạn không áp dụng, đánh đổi, ba ca kiểm thử và hai trigger xem lại. Xử lý rõ giới hạn đồng bộ nền của hệ điều hành. Có thể để quyết định ở trạng thái Proposed nếu còn thiếu thông tin.

### 13.2. Câu hỏi phân tích ADR có sẵn

Giả sử bạn đọc được bản ghi cũ:

> ADR-003. Chọn SQLite cho tất cả dữ liệu. Trạng thái: Accepted. Lý do: SQLite rất nhanh. Mọi màn hình phải đọc SQLite. Dữ liệu được đồng bộ nền 5 phút/lần.

Hãy chỉ ra ít nhất **sáu lỗ hổng** khiến ADR này khó áp dụng an toàn và đề xuất thông tin cần bổ sung.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Nếu chọn Quyết định B — lưu offline:**

- Bối cảnh: kiểm kê ở khu vực mất mạng, ảnh minh chứng có thể lớn, có xác thực tài khoản tổ chức, dữ liệu phải giữ qua restart.
- Phương án: (1) chỉ gửi server khi online; (2) cache chỉ đọc; (3) local-first + outbox, file attachment trong vùng lưu quản lý và metadata đồng bộ.
- Lựa chọn tạm: phương án (3) cho báo cáo được phép lưu offline, với điều kiện bảo vệ dữ liệu hợp lệ.
- Tiền điều kiện: DB có transaction; backend hỗ trợ idempotency và revision; có chính sách cô lập cache A/B; dữ liệu/ảnh được phép lưu trên thiết bị; có cơ chế quản lý dung lượng và mất quyền truy cập tệp.
- Phạm vi loại trừ: quyết định quyền truy cập cuối cùng, dữ liệu không cho phép lưu local và yêu cầu phản hồi thời gian thực.
- Hậu quả: UX offline tốt hơn, nhưng thêm chi phí migration, xử lý ảnh, retry, conflict và test thiết bị.
- Kiểm thử: mất mạng lưu được báo cáo và ảnh vẫn còn sau restart; server đã nhận nhưng phản hồi mất thì retry không trùng; chuyển tài khoản không lộ nội dung; khi hết dung lượng không báo “đã lưu”.
- Trạng thái đồng bộ: thực hiện khi foreground/OS cho phép; không hứa đúng mỗi 5 phút.
- Trigger review: sản phẩm cấm lưu ảnh trên thiết bị, backend thay đổi idempotency, tỷ lệ mất dữ liệu tăng, cách lưu tệp không còn phù hợp phiên bản OS.

**Nếu chọn Quyết định A — chia sẻ mã:**

- Phân biệt chia sẻ nghiệp vụ/dữ liệu với chia sẻ UI. KMP + native UI có thể là phương án thử nghiệm hợp lý nếu nhóm có Kotlin/Swift, nhưng không bắt buộc sẽ là phương án cuối.
- Flutter là phương án cần prototype thực tế về camera/QR, lưu ảnh, permissions, đồng bộ nền và khả năng bảo trì; không có bảo đảm “100% chung mã”.
- Cần đo công sức từ prototype trên cả Android và iOS, đặc biệt với tích hợp SDK gốc và kiểm thử khi app bị hệ điều hành dừng.
- Giữ ADR ở Proposed cho đến khi kiểm tra các phần có rủi ro cao.

**Sáu lỗ hổng của ADR-003:** “tất cả dữ liệu” không có ranh giới; không mô tả dữ liệu nhạy cảm; không phân biệt cache với quyền truy cập máy chủ; không có phương án khác; “SQLite rất nhanh” thiếu bằng chứng thiết bị/tác vụ; không có chính sách đồng bộ/xung đột/idempotency; cam kết 5 phút ở nền thiếu cơ sở OS; không có tiêu chí test; không có trigger thay thế; không ghi người quyết định/ngày/bối cảnh. Cần bổ sung các mục tương ứng và có thể tạo ADR mới thay thế nếu thay đổi bản chất quyết định.

</details>

## 14. Checklist áp dụng trong công việc

- [ ] ADR tập trung vào **một quyết định kiến trúc có ý nghĩa**.
- [ ] Phạm vi ứng dụng, loại dữ liệu và nền tảng được nêu rõ.
- [ ] Bối cảnh có yêu cầu, ràng buộc và sự thật đã kiểm chứng.
- [ ] Có ít nhất một phương án thay thế đủ thực tế.
- [ ] Chỉ rõ **tiền điều kiện, giả định, giới hạn không áp dụng**.
- [ ] Có giải thích nguyên nhân chọn và hậu quả phải chấp nhận.
- [ ] Ghi sự khác biệt Android/iOS, SDK, vòng đời, quyền và tác vụ nền nếu liên quan.
- [ ] Có tiêu chí nghiệm thu và bằng chứng có thể kiểm chứng.
- [ ] Có trigger xem xét lại, người chịu trách nhiệm và cách thay thế.
- [ ] Trạng thái ADR phản ánh **quyết định**, còn trạng thái triển khai theo PR/ticket.
- [ ] Quyết định mới nối liên kết với quyết định bị thay thế; không xóa lịch sử.
- [ ] Tệp ADR dễ tìm và được liên kết từ nơi lập trình viên thực hiện thay đổi.

## Tài liệu tham khảo và hướng đọc tiếp

Các nguồn sau hỗ trợ **kiểm chứng phần kỹ thuật của một ADR**, nhất là khi quyết định liên quan Android/iOS:

1. [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture).
2. [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first).
3. [Android Developers — WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started).
4. [Android Developers — Permissions overview](https://developer.android.com/guide/topics/permissions/overview).
5. [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).
6. [Apple Developer — Keychain Services](https://developer.apple.com/documentation/security/keychain_services).
7. [Kotlin — Kotlin Multiplatform overview](https://kotlinlang.org/docs/multiplatform/kmp-overview.html).
8. [Flutter — Platform-specific code](https://docs.flutter.dev/platform-integration/platform-channels).
9. [React Native — Platform-specific code](https://reactnative.dev/docs/platform-specific-code).

**Ghi nhớ:** Một quyết định kiến trúc tốt chỉ có ý nghĩa **trong điều kiện nó được đưa ra**. ADR lưu lại cả lựa chọn và ranh giới để nhóm biết **khi nào tiếp tục áp dụng, khi nào phải kiểm chứng thêm và khi nào cần thay thế**.
