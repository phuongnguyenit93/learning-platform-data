# Phân biệt thất bại do hạ tầng với sai khác hành vi cần kiểm tra

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt thất bại của hạ tầng kiểm thử, lỗi môi trường, lỗi dữ liệu, lỗi test harness và failure do hành vi sản phẩm.
2. Nhận diện trường hợp một sự cố hạ tầng nằm ngoài phạm vi test và trường hợp khả năng chịu lỗi của hạ tầng chính là yêu cầu của sản phẩm.
3. Thu thập bằng chứng từ test runner, dịch vụ, mạng, cơ sở dữ liệu, log, metric và trace để xác định phạm vi ảnh hưởng.
4. Thực hiện triage có thứ tự, tái hiện có kiểm soát và ghi nhận trạng thái PASS, FAIL, BLOCKED hoặc INCONCLUSIVE phù hợp.
5. Sử dụng health check, kiểm tra tiền điều kiện, retry có giới hạn và phân tích flaky test mà không che giấu defect.
6. Thiết kế môi trường cô lập, mô phỏng sự cố và kiểm thử khả năng phục hồi theo rủi ro.

## 1. Một test thất bại không nhất thiết có nghĩa sản phẩm bị lỗi

Một pipeline chạy kiểm thử API thanh toán và báo lỗi kết nối. Người kiểm thử nhìn thấy test đỏ, nhưng chưa biết nguyên nhân nằm ở đâu:

- Test runner không kết nối được mạng.
- DNS hoặc chứng thư của môi trường kiểm thử có vấn đề.
- Cổng thanh toán sandbox đang ngừng hoạt động.
- Dịch vụ thanh toán của sản phẩm không khởi động.
- Sản phẩm gọi sai endpoint hoặc gửi sai thông tin xác thực.
- Sản phẩm không xử lý timeout theo yêu cầu.

Các nguyên nhân này có thể tạo ra cùng một biểu hiện ban đầu: test không hoàn thành. Nhưng ý nghĩa chất lượng và cách xử lý rất khác nhau.

**Thất bại do hạ tầng kiểm thử** xảy ra khi nền tảng hoặc phụ thuộc cần để chạy test không sẵn sàng, không ổn định hoặc không đáp ứng điều kiện đã thỏa thuận, khiến phép kiểm thử không thể tạo ra bằng chứng đáng tin cậy về hành vi sản phẩm.

**Sai khác hành vi sản phẩm cần kiểm tra** xảy ra khi hệ thống đang được kiểm thử không đáp ứng yêu cầu, hợp đồng hoặc thuộc tính mong đợi trong điều kiện hợp lệ. Sai khác có thể xuất hiện ở chức năng, xử lý lỗi, hiệu năng, bảo mật, khả năng phục hồi hoặc độ tin cậy.

Không được phân loại chỉ dựa trên thông báo lỗi đầu tiên. Ví dụ, dịch vụ cơ sở dữ liệu ngừng hoạt động có thể là sự cố môi trường nếu test yêu cầu cơ sở dữ liệu phải sẵn sàng trước khi bắt đầu. Nhưng nếu test đang xác minh sản phẩm phải tiếp tục phục vụ ở chế độ suy giảm khi một replica bị mất, cùng sự cố đó lại là điều kiện kiểm thử và phản ứng của sản phẩm mới là đối tượng đánh giá.

Điều cần xác định trước tiên là: **sự cố nằm ngoài phạm vi cần kiểm tra, hay chính phản ứng của sản phẩm trước sự cố là hành vi cần được xác minh?**

## 2. Phân biệt các lớp có thể gây ra test failure

Một kết quả test đỏ có thể đến từ nhiều lớp. Phân loại đúng giúp giao sự cố cho đúng người và tránh tạo defect không có căn cứ.

| Lớp | Biểu hiện thường gặp | Câu hỏi cần xác minh |
| --- | --- | --- |
| Test case hoặc assertion | Expected result sai, selector không còn đúng, test dùng sai endpoint | Test có phản ánh yêu cầu và phiên bản hiện tại không? |
| Test harness/runner | Runner bị treo, hết tài nguyên, thiếu thư viện hoặc cấu hình | Công cụ thực thi có hoạt động đúng không? |
| Mạng và phân giải tên | DNS lỗi, route không tới được, packet loss, TLS handshake thất bại | Kết nối từ đúng runner tới đúng đích có hoạt động không? |
| Hạ tầng môi trường | Container không chạy, node thiếu tài nguyên, volume đầy, service chưa sẵn sàng | Môi trường có đạt điều kiện vào của test không? |
| Dữ liệu kiểm thử | Tài khoản bị khóa, dữ liệu bị test khác thay đổi, fixture thiếu | Tiền điều kiện và dữ liệu có đúng như thiết kế không? |
| Phụ thuộc bên ngoài | Sandbox nhà cung cấp lỗi, API bên thứ ba giới hạn tốc độ | Phụ thuộc có thuộc phạm vi test và có đang hoạt động không? |
| Cấu hình triển khai | Sai biến môi trường, feature flag, chứng thư, quyền hoặc endpoint | Build và cấu hình có đúng phiên bản, đúng môi trường không? |
| Hành vi sản phẩm | Sai kết quả, lỗi xử lý, crash, vi phạm hợp đồng hoặc không phục hồi | Sản phẩm có vi phạm oracle trong điều kiện hợp lệ không? |

Các lớp có thể liên quan đồng thời. Ví dụ, chứng thư TLS hết hạn có thể do môi trường test cấu hình sai; cũng có thể là defect quản lý vòng đời chứng thư của chính sản phẩm nếu yêu cầu vận hành quy định sản phẩm phải tự gia hạn. Cần xác định quyền sở hữu và phạm vi yêu cầu thay vì gắn nhãn theo tên thành phần.

## 3. Phạm vi kiểm thử quyết định cách phân loại

Không thể nói một thành phần luôn là “hạ tầng ngoài phạm vi” hoặc luôn là “một phần của sản phẩm”. Ranh giới được xác định bởi mục tiêu kiểm thử và cam kết chất lượng.

### 3.1. Khi phụ thuộc là điều kiện đầu vào

Ví dụ, một test kiểm tra công thức tính tổng đơn hàng. Cơ sở dữ liệu test phải sẵn sàng để đọc dữ liệu sản phẩm. Nếu cơ sở dữ liệu test bị dừng trước khi test bắt đầu:

- Test chưa thực hiện được phép tính cần kiểm tra.
- Không có bằng chứng rằng công thức tính tổng đúng hay sai.
- Trạng thái phù hợp thường là BLOCKED hoặc môi trường không sẵn sàng.
- Cần khôi phục cơ sở dữ liệu rồi chạy lại theo quy trình.

Không nên báo defect tính tổng chỉ vì test không truy cập được dữ liệu.

### 3.2. Khi phụ thuộc nằm trong phạm vi hành vi cần kiểm tra

Ví dụ, yêu cầu của sản phẩm quy định:

- Nếu một node ứng dụng bị mất, request mới phải được chuyển tới node còn hoạt động.
- Nếu một replica cơ sở dữ liệu không sẵn sàng, dịch vụ vẫn phải đọc từ replica hợp lệ theo chính sách.
- Nếu cổng thanh toán timeout, đơn không được tự đánh dấu đã thanh toán.
- Khi hàng đợi tạm thời ngừng nhận message, sản phẩm phải giữ trạng thái và xử lý lại sau khi phụ thuộc phục hồi.

Trong các trường hợp này, việc tạo hoặc mô phỏng sự cố là một phần của test. Nếu sản phẩm không đáp ứng hành vi đã cam kết, đó có thể là failure của sản phẩm dù nguyên nhân ban đầu là một sự kiện hạ tầng.

### 3.3. Ma trận phạm vi

| Mục tiêu test | Sự cố xảy ra | Phạm vi | Cách kết luận ban đầu |
| --- | --- | --- | --- |
| Kiểm tra phép tính giá | Database test dừng trước khi setup | Điều kiện vào không đạt | BLOCKED |
| Kiểm tra phục hồi sau khi mất database replica | Một replica bị dừng có chủ đích | Sự cố thuộc kịch bản | Đánh giá phản ứng sản phẩm; FAIL nếu vi phạm yêu cầu |
| Kiểm tra API qua sandbox | Nhà cung cấp sandbox ngừng dịch vụ ngoài kế hoạch | Phụ thuộc ngoài phạm vi kiểm soát | BLOCKED hoặc INCONCLUSIVE |
| Kiểm tra xử lý timeout cổng thanh toán | Test chủ động tạo timeout | Điều kiện lỗi thuộc kịch bản | FAIL nếu sản phẩm xử lý sai |
| Kiểm tra hiệu năng | Runner bị CPU throttling ngoài kế hoạch | Phép đo không còn hợp lệ | Hủy phép đo, điều tra môi trường |
| Kiểm tra khả năng chịu tải | Node bị giới hạn CPU theo kịch bản | Điều kiện thử đã định nghĩa | Đánh giá SLO và hành vi suy giảm |

Một sự cố không tự quyết định kết luận. Test basis, điều kiện vào, phạm vi và mục tiêu mới quyết định cách diễn giải.

## 4. Phân biệt môi trường không sẵn sàng với sản phẩm không sẵn sàng

Một ứng dụng không phản hồi có thể do môi trường hoặc do chính ứng dụng. Cần quan sát nhiều lớp thay vì dựa vào một tín hiệu.

### 4.1. Kiểm tra theo lớp

1. **Runner:** tiến trình test còn hoạt động không? Có hết CPU, bộ nhớ, disk hoặc timeout cục bộ không?
2. **Mạng:** runner có phân giải đúng tên máy, thiết lập kết nối và hoàn tất TLS không?
3. **Hạ tầng:** node, container, pod, volume, load balancer và service discovery có sẵn sàng không?
4. **Phụ thuộc:** database, cache, queue và API ngoài có đáp ứng health check không?
5. **Ứng dụng:** tiến trình ứng dụng có chạy, nhận request và xử lý theo hợp đồng không?
6. **Dữ liệu:** tài khoản, quyền, trạng thái và bản ghi cần thiết có đúng không?
7. **Kết quả:** actual result có vi phạm expected result hoặc bất biến đã xác định không?

Không nhất thiết mọi test phải kiểm tra tất cả các lớp. Chọn các điểm quan sát phù hợp với phạm vi và mức rủi ro.

### 4.2. Liveness và readiness

Hai loại health check thường gặp:

- **Liveness:** tiến trình có còn sống và cần tiếp tục chạy không? Nếu liveness thất bại liên tục, nền tảng có thể khởi động lại tiến trình.
- **Readiness:** ứng dụng đã sẵn sàng nhận traffic hoặc thực hiện chức năng cần thiết chưa? Một tiến trình sống nhưng chưa kết nối được database có thể chưa sẵn sàng.

Health check cần phản ánh đúng mục tiêu. Nếu readiness kiểm tra một phụ thuộc không cần thiết cho mọi chức năng, ứng dụng có thể bị đánh dấu không sẵn sàng quá rộng. Nếu health check quá nông, ứng dụng có thể được đánh dấu sẵn sàng dù không thể thực hiện chức năng quan trọng.

Health check PASS cũng không chứng minh toàn bộ chức năng đúng. Nó chỉ xác nhận các điều kiện mà endpoint health check đã kiểm tra.

### 4.3. Phân biệt lỗi khởi động với lỗi trong lúc phục vụ

- **Startup failure:** ứng dụng không thể khởi động do thiếu cấu hình, migration lỗi, secret không có hoặc phụ thuộc thiết yếu chưa sẵn sàng.
- **Runtime failure:** ứng dụng đã chạy nhưng một request hoặc luồng xử lý gặp lỗi.
- **Degradation:** ứng dụng vẫn hoạt động nhưng chất lượng giảm, ví dụ phản hồi chậm hoặc tạm mất một chức năng phụ.
- **Recovery failure:** ứng dụng không trở lại trạng thái mong đợi sau khi phụ thuộc hoặc node đã phục hồi.

Các trạng thái này có thể là lỗi môi trường hoặc lỗi sản phẩm tùy yêu cầu. Ví dụ startup phụ thuộc database có thể là thiết kế được chấp nhận; nhưng nếu yêu cầu quy định ứng dụng phải khởi động ở chế độ chỉ đọc khi database ghi chưa sẵn sàng, startup failure có thể là failure của sản phẩm.

## 5. Bằng chứng cần thu thập khi test thất bại

Mục tiêu của triage là tái dựng được điều gì đã xảy ra, ở đâu, trong điều kiện nào và có liên quan đến yêu cầu nào.

### 5.1. Thông tin nhận diện lần chạy

- Test case ID và run ID.
- Build, commit hoặc artifact version.
- Môi trường, namespace, worker và node.
- Thời điểm bắt đầu/kết thúc, múi giờ.
- Cấu hình và feature flag có liên quan.
- Dữ liệu đầu vào, trạng thái ban đầu và request ID.

### 5.2. Bằng chứng từ test runner

- Tên test và bước thất bại.
- Stack trace và loại exception.
- Timeout thực tế và timeout cấu hình.
- Request/response đã lọc dữ liệu nhạy cảm.
- Thông tin retry, số lần chạy và thời điểm.
- Phiên bản framework, driver hoặc browser nếu liên quan.

### 5.3. Bằng chứng từ hệ thống

- Log có timestamp và correlation ID.
- Metric CPU, memory, disk, network và connection pool.
- Trace xuyên dịch vụ.
- Trạng thái container/node và sự kiện orchestration.
- Log database, queue hoặc dịch vụ ngoài.
- Health check và readiness tại thời điểm sự cố.

### 5.4. Phân biệt quan sát với suy luận

Ví dụ:

| Quan sát | Suy luận chưa được chứng minh |
| --- | --- |
| Request trả 503 | “Ứng dụng chắc chắn có defect.” |
| Container bị restart | “Mã nguồn bị memory leak.” |
| DNS query timeout từ runner | “API provider bị hỏng.” |
| Database connection pool hết kết nối | “Database server bị sập.” |
| Test pass khi chạy lại | “Không có defect.” |

Ghi lại sự kiện quan sát được trước. Sau đó nêu giả thuyết và bằng chứng cần kiểm tra để xác nhận hoặc bác bỏ giả thuyết.

## 6. Quy trình triage có thứ tự

Khi một test đỏ, không nên lập tức sửa assertion hoặc chạy lại nhiều lần. Hãy đi theo trình tự giúp bảo toàn bằng chứng và phân loại đúng.

### Bước 1 — Bảo toàn trạng thái và bằng chứng

- Ghi run ID, build, test ID và thời điểm.
- Lưu log, response, trace, ảnh hoặc trạng thái cần thiết.
- Ghi dữ liệu và tiền điều kiện.
- Không cleanup dữ liệu cần giữ để tái hiện defect trước khi lưu bằng chứng.

### Bước 2 — Xác định điểm thất bại

Phân biệt test thất bại ở:

- Setup hoặc health check trước test.
- Kết nối tới môi trường hoặc phụ thuộc.
- Thực thi thao tác.
- Assertion so sánh expected và actual.
- Cleanup sau test.

Một lỗi cleanup sau khi assertion đã PASS không nên tự động làm sai lệch kết luận chức năng. Cần báo riêng test result và cleanup result theo quy ước nhóm.

### Bước 3 — Xác minh điều kiện vào

Kiểm tra build, endpoint, credential, dữ liệu, quyền, dịch vụ phụ thuộc và cấu hình. Nếu một điều kiện thiết yếu không đạt và nằm ngoài phạm vi test, phép kiểm thử có thể BLOCKED.

### Bước 4 — Đối chiếu với test basis

Xác định hành vi mong đợi trong điều kiện đó. Nếu yêu cầu có quy định timeout, retry, fallback hoặc degraded mode, đây là một phần của oracle.

### Bước 5 — Tái hiện có kiểm soát

Khi an toàn và có thể thực hiện, lặp lại cùng test với:

- Cùng build và cấu hình.
- Cùng dữ liệu hoặc fixture được khôi phục.
- Cùng điều kiện mạng/phụ thuộc nếu đó là biến cần kiểm tra.
- Một thay đổi có chủ đích tại mỗi lần thử để cô lập nguyên nhân.

Không thay đổi đồng thời nhiều điều kiện rồi kết luận nguyên nhân từ kết quả.

### Bước 6 — Phân loại và giao việc

- Lỗi runner hoặc hạ tầng test: giao người quản lý môi trường.
- Dữ liệu sai hoặc fixture hỏng: sửa setup/dữ liệu và đánh giá lại lần chạy.
- Test harness hoặc assertion sai: sửa test và xác minh lại test basis.
- Phụ thuộc ngoài không sẵn sàng: chờ hoặc dùng sandbox/mô phỏng theo phạm vi đã duyệt.
- Sai khác hành vi sản phẩm: ghi defect với bằng chứng và điều kiện tái hiện.
- Chưa đủ căn cứ: ghi INCONCLUSIVE và nêu câu hỏi cần làm rõ.

~~~mermaid
flowchart TD
    A["Test báo lỗi"] --> B["Lưu log, ID, phiên bản và dữ liệu"]
    B --> C{"Thất bại xảy ra ở setup hay khi kiểm tra hành vi?"}
    C -->|"Setup/health check"| D{"Điều kiện môi trường có đạt?"}
    D -->|"Không"| E["BLOCKED: xử lý môi trường hoặc phụ thuộc"]
    D -->|"Có"| F["Kiểm tra runner, cấu hình và test harness"]
    C -->|"Thực thi/assertion"| G{"Có oracle áp dụng và dữ liệu hợp lệ?"}
    G -->|"Không"| H["INCONCLUSIVE: làm rõ test basis hoặc dữ liệu"]
    G -->|"Có"| I{"Actual có vi phạm oracle?"}
    I -->|"Không"| J["Đánh giá timeout, flaky test hoặc lỗi cleanup"]
    I -->|"Có"| K["FAIL: ghi defect và điều tra nguyên nhân"]
~~~

## 7. Retry, rerun và nguy cơ che giấu defect

Retry có thể hữu ích với lỗi tạm thời, nhưng dùng retry sai cách sẽ làm mất tín hiệu về lỗi thật.

### 7.1. Phân biệt retry và rerun

- **Retry:** lặp lại một thao tác hoặc request trong cùng test, thường theo chính sách timeout/backoff.
- **Rerun:** chạy lại toàn bộ test hoặc job, có thể tạo setup và dữ liệu mới.

Retry phù hợp khi hợp đồng cho phép thao tác lặp an toàn hoặc có idempotency key. Với thao tác tạo đơn hoặc thanh toán, retry không có kiểm soát có thể tạo tác động trùng.

### 7.2. Retry có giới hạn

Một chính sách retry nên xác định:

- Loại lỗi được retry.
- Số lần tối đa.
- Khoảng chờ hoặc exponential backoff.
- Jitter nếu nhiều worker có thể retry cùng lúc.
- Deadline tổng thể.
- Điều kiện dừng khi lỗi không thể phục hồi.
- Cách ghi nhận lần đầu và các lần tiếp theo.

Không retry vô hạn. Không retry mọi HTTP 4xx như thể đó là lỗi tạm thời; nhiều lỗi 4xx phản ánh request hoặc quyền không hợp lệ.

### 7.3. Không biến flaky test thành test xanh giả

Flaky test là test có thể cho kết quả khác nhau khi chạy lại trong điều kiện tưởng như giống nhau. Nguyên nhân có thể là:

- Race condition.
- Dữ liệu dùng chung.
- Chờ thời gian cố định thay vì chờ điều kiện.
- Phụ thuộc mạng hoặc dịch vụ ngoài.
- Test không cleanup hoặc không reset trạng thái.
- Assertion dựa trên thứ tự không được cam kết.
- Sản phẩm có defect chỉ xuất hiện theo lịch thực thi.

Nếu một test FAIL rồi PASS khi rerun, không được xóa lần FAIL khỏi báo cáo. Ghi nhận cả hai kết quả, phân tích điều kiện và xác định test có ổn định không. Một defect race condition có thể khó tái hiện và chính sự không ổn định là tín hiệu quan trọng.

### 7.4. Chờ theo điều kiện thay vì sleep cố định

Trong test bất đồng bộ, thay vì chờ 10 giây rồi giả định event đã xử lý, hãy polling một điều kiện có giới hạn thời gian:

~~~python
deadline = now() + 30
while now() < deadline:
    order = get_order(order_id)
    if order.status == "PAID":
        break
    wait(0.5)
else:
    raise TimeoutError("Order did not reach PAID")
~~~

Đây là mã giả. Trong thực tế, cần dùng clock và wait phù hợp với framework. Timeout vẫn là bằng chứng cần điều tra: có thể môi trường chậm, event chưa đến hoặc sản phẩm không xử lý sự kiện đúng.

## 8. Tính ổn định và cô lập môi trường

Môi trường kiểm thử cần đủ ổn định để phép đo có ý nghĩa, nhưng cũng cần cho phép tạo điều kiện lỗi có kiểm soát khi mục tiêu là kiểm tra khả năng phục hồi.

### 8.1. Kiểm soát phiên bản và cấu hình

Ghi lại:

- Build của từng dịch vụ.
- Phiên bản schema hoặc migration.
- Endpoint và loại phụ thuộc (mock, sandbox hay dịch vụ thật).
- Feature flag và cấu hình liên quan.
- Runtime, trình duyệt, driver và công cụ test.
- Múi giờ, locale và đồng hồ nếu ảnh hưởng hành vi.

Hai lần chạy có thể khác nhau dù cùng test case nếu build hoặc cấu hình khác. Không so sánh kết quả mà bỏ qua phiên bản.

### 8.2. Cô lập tài nguyên

- Namespace hoặc tenant riêng theo run.
- Dữ liệu có owner tag.
- Queue, topic và bucket riêng khi có thể.
- Tài khoản và request ID riêng cho test ghi.
- Hạn chế test cùng thay đổi một fixture.
- Cleanup theo đúng owner và lưu lại dữ liệu cần điều tra.

Nếu tài nguyên phải dùng chung, cần xác định giới hạn concurrency và cơ chế khóa hoặc đồng bộ. Không dùng một tài khoản chung cho mọi test nếu test thay đổi trạng thái của tài khoản.

### 8.3. Kiểm tra môi trường trước khi chạy

Preflight có thể xác minh:

- Runner còn tài nguyên và công cụ cần thiết.
- DNS, TLS và kết nối tới endpoint.
- Dịch vụ trong phạm vi test đã readiness.
- Database, queue hoặc sandbox có thể truy cập.
- Credential và quyền hợp lệ.
- Fixture và dữ liệu ban đầu tồn tại.
- Clock và timezone phù hợp.

Preflight nên nhanh và chỉ kiểm tra điều kiện thiết yếu. Không biến health check thành một bộ test chức năng khác quá dài; nếu preflight thất bại, ghi rõ điều kiện nào không đạt.

## 9. Kiểm thử lỗi hạ tầng có chủ đích

Để đánh giá khả năng phục hồi, nhóm có thể chủ động tạo sự cố trong môi trường kiểm thử được phép. Đây là kiểm thử fault injection hoặc resilience testing.

### 9.1. Nguyên tắc an toàn và có kiểm soát

Trước khi tạo lỗi:

1. Xác định mục tiêu, phạm vi và yêu cầu cần xác minh.
2. Chỉ dùng môi trường và tài nguyên được phê duyệt.
3. Định nghĩa điều kiện bắt đầu, thời gian tác động và điều kiện dừng.
4. Chuẩn bị cách quan sát, khôi phục và cleanup.
5. Đảm bảo không tác động người dùng hoặc dữ liệu production.
6. Có kế hoạch dừng nếu sự cố vượt phạm vi.

### 9.2. Các dạng fault injection thường gặp

| Sự cố mô phỏng | Hành vi cần kiểm tra |
| --- | --- |
| Tăng độ trễ mạng | Timeout, deadline và trải nghiệm khi phản hồi chậm. |
| Mất kết nối tạm thời | Retry, circuit breaker và phục hồi kết nối. |
| Database read replica không sẵn sàng | Chuyển nguồn đọc hoặc báo lỗi đúng hợp đồng. |
| Queue ngừng nhận message | Giữ thông điệp, backpressure hoặc xử lý lỗi theo thiết kế. |
| Dịch vụ phụ thuộc trả 5xx | Degraded mode, fallback hoặc thông báo phù hợp. |
| Process bị dừng đột ngột | Khởi động lại, khôi phục trạng thái và không tạo tác động trùng. |
| Disk gần đầy | Cảnh báo, từ chối ghi an toàn và bảo toàn dữ liệu. |

Không phải sản phẩm nào cũng phải phục hồi theo cùng cách. Expected behavior phải được xác định trước từ yêu cầu độ tin cậy, SLO, hợp đồng và rủi ro.

### 9.3. Ví dụ: cổng thanh toán timeout

Giả sử hệ thống gửi yêu cầu thanh toán và không nhận phản hồi trước deadline.

Kịch bản:

1. Tạo đơn ở trạng thái PENDING_PAYMENT.
2. Dùng sandbox hoặc mock có khả năng trì hoãn phản hồi.
3. Gửi yêu cầu với transaction ID và idempotency key đã xác định.
4. Làm cho phản hồi không đến trước deadline.
5. Quan sát trạng thái đơn, log, retry và thông báo người dùng.
6. Sau đó cho phụ thuộc trả kết quả hoặc chạy đối soát theo kịch bản.

Các kỳ vọng cần được quy định:

- Đơn không được đánh dấu PAID chỉ vì request đã gửi.
- Trạng thái có thể là PAYMENT_UNKNOWN hoặc trạng thái chờ đối soát nếu hợp đồng quy định.
- Retry không tạo giao dịch trùng.
- Khi có kết quả xác nhận, trạng thái cuối phải nhất quán.
- Người dùng nhận thông tin không khẳng định sai về kết quả thanh toán.

Nếu sản phẩm tự đánh dấu PAID khi chưa có xác nhận, đó là sai khác hành vi. Nếu sandbox ngừng hoạt động ngoài kế hoạch trước khi kịch bản bắt đầu, test có thể BLOCKED.

## 10. Đánh giá kết quả và trạng thái test

Tên trạng thái có thể khác giữa công cụ, nhưng ý nghĩa cần nhất quán.

| Trạng thái | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| PASS | Test thực hiện trong điều kiện hợp lệ và actual đáp ứng oracle. | Dịch vụ phục hồi trong thời gian cam kết và không tạo giao dịch trùng. |
| FAIL | Actual vi phạm yêu cầu hoặc thuộc tính đã xác định. | Đơn bị đánh dấu PAID dù không có xác nhận thanh toán. |
| BLOCKED | Không thể thực hiện hoặc đánh giá do điều kiện thiết yếu chưa sẵn sàng ngoài phạm vi test. | Runner không kết nối được môi trường trước khi bắt đầu. |
| INCONCLUSIVE | Có quan sát nhưng chưa đủ căn cứ xác định đúng/sai. | Log bị thiếu và không thể xác định request đã tới provider hay chưa. |
| SKIPPED | Test không được thực hiện theo quyết định hoặc điều kiện skip đã định nghĩa. | Test dành cho nền tảng không nằm trong matrix build hiện tại. |

Một test bị timeout không tự động là BLOCKED. Nếu timeout là điều kiện lỗi được kiểm tra và sản phẩm vi phạm deadline, đó có thể là FAIL. Nếu timeout do runner bị treo ngoài phạm vi và không thể đo hành vi sản phẩm, test có thể BLOCKED hoặc INCONCLUSIVE tùy bằng chứng.

## 11. Ví dụ triage hoàn chỉnh: API tạo đơn trả 503

### 11.1. Bối cảnh

Test API tạo đơn gửi request hợp lệ tới Order Service và nhận HTTP 503. Test có mục tiêu xác minh sản phẩm tạo đơn khi tồn kho đủ.

### 11.2. Các bước phân tích

| Bước | Bằng chứng cần kiểm tra | Diễn giải có thể có |
| --- | --- | --- |
| 1. Kiểm tra runner | Runner có tài nguyên, DNS và TLS hoạt động không? | Nếu runner không kết nối được endpoint, môi trường test chưa sẵn sàng. |
| 2. Kiểm tra gateway | Gateway có route tới Order Service không? | Nếu route thiếu hoặc upstream không healthy, sự cố có thể nằm ở triển khai/môi trường. |
| 3. Kiểm tra Order Service | Process có chạy, readiness và log ra sao? | Nếu ứng dụng crash do lỗi khởi tạo, cần xác định cấu hình hay defect khởi động. |
| 4. Kiểm tra phụ thuộc | Inventory Service hoặc database có sẵn sàng không? | Nếu phụ thuộc ngoài phạm vi test bị dừng ngoài kế hoạch, có thể BLOCKED. |
| 5. Kiểm tra yêu cầu | Order Service phải trả gì khi Inventory Service timeout? | Nếu yêu cầu quy định mã lỗi hoặc degraded behavior, đối chiếu với oracle. |
| 6. Tái hiện | Dùng fixture và phụ thuộc ổn định, sau đó mô phỏng timeout có chủ đích | Xác định sản phẩm có xử lý đúng điều kiện lỗi hay không. |

### 11.3. Các kết luận khác nhau

- Nếu gateway cấu hình sai route do môi trường test chưa được triển khai đúng, test BLOCKED; sửa môi trường rồi chạy lại.
- Nếu Order Service gửi request tới endpoint sai dù cấu hình hợp lệ, có thể là FAIL của sản phẩm.
- Nếu Inventory Service timeout ngoài kế hoạch và test không kiểm tra khả năng chịu lỗi, test có thể BLOCKED.
- Nếu test chủ động mô phỏng Inventory Service timeout và Order Service tạo đơn thành công giả, test FAIL.
- Nếu không có trace và log để xác định request đã tới đâu, kết luận có thể INCONCLUSIVE; cần cải thiện khả năng quan sát và tái hiện.

Không được chỉ nhìn mã 503 để quy trách nhiệm cho một thành phần. Cần kết hợp bằng chứng từ các lớp và phạm vi test.

## 12. Mẫu ghi nhận sự cố môi trường hoặc test failure

Khi triage, ghi tối thiểu:

| Trường | Nội dung |
| --- | --- |
| Test ID / Run ID | Mã test và lần chạy |
| Build/config | Phiên bản sản phẩm, phụ thuộc và cấu hình |
| Environment | Môi trường, namespace, runner, node |
| Time | Thời điểm và múi giờ |
| Preconditions | Dữ liệu và trạng thái ban đầu |
| Failure point | Setup, kết nối, thực thi, assertion hay cleanup |
| Actual result | Kết quả quan sát nguyên văn hoặc đã lọc dữ liệu nhạy cảm |
| Evidence | Log, metric, trace, response, screenshot và health status |
| Scope | Sự cố nằm ngoài hay trong phạm vi test |
| Hypothesis | Giả thuyết nguyên nhân, tách khỏi sự kiện đã xác nhận |
| Classification | Product failure, environment issue, test issue, dependency issue hoặc inconclusive |
| Next action | Người phụ trách, việc cần làm và điều kiện chạy lại |

### 12.1. Ví dụ ghi nhận ngắn

**TC-ORDER-08 — Tạo đơn khi tồn kho đủ**

- Run ID: RUN-4821.
- Build: Order Service build 245, Inventory Service build 118.
- Environment: integration-test, runner-03.
- Preconditions: SKU-TEST-4821 ACTIVE, tồn kho 5, request quantity 2.
- Failure point: API request trả 503 trước assertion về đơn hàng.
- Evidence: gateway log cho thấy upstream reset; Inventory Service readiness không đạt trong cùng khoảng thời gian.
- Phạm vi: test này chỉ kiểm tra luồng tạo đơn thông thường; khả năng chịu lỗi inventory chưa thuộc kịch bản.
- Kết luận: BLOCKED do phụ thuộc môi trường chưa sẵn sàng; chưa có bằng chứng về sai khác nghiệp vụ của Order Service.
- Next action: khôi phục Inventory Service, xác minh readiness, giữ run ID và chạy lại.

Nếu test khác có mục tiêu kiểm tra hành vi khi Inventory Service không sẵn sàng, cần dùng một kịch bản riêng và oracle tương ứng.

## 13. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Mọi test đỏ đều tạo defect sản phẩm | Tạo defect giả, làm sai số liệu chất lượng | Xác định điểm thất bại, điều kiện vào và phạm vi test trước. |
| Mọi lỗi kết nối đều gán cho hạ tầng | Bỏ sót lỗi endpoint, xác thực, timeout hoặc retry của sản phẩm | Kiểm tra từ runner qua gateway tới ứng dụng và phụ thuộc. |
| Retry đến khi test PASS | Che giấu flaky test hoặc lỗi tạm thời của sản phẩm | Lưu mọi lần chạy, giới hạn retry và phân tích nguyên nhân. |
| Dùng health check làm bằng chứng duy nhất | Có thể bỏ sót lỗi chức năng hoặc readiness không đúng | Kết hợp health, request thực và quan sát trạng thái. |
| Không ghi build/config | Không tái hiện được sự cố giữa các phiên bản | Gắn phiên bản và cấu hình vào mọi run. |
| Chạy lại nhưng không khôi phục dữ liệu | Lần chạy sau dùng trạng thái khác | Reset fixture hoặc tạo dữ liệu mới theo run. |
| Dùng sleep cố định cho hệ thống bất đồng bộ | Test chậm hoặc flaky | Chờ điều kiện với deadline và lưu timeout. |
| Cleanup trước khi lưu bằng chứng | Mất dữ liệu cần điều tra | Capture evidence và retain có thời hạn khi cần. |
| Coi sự cố phụ thuộc là ngoài phạm vi trong mọi trường hợp | Bỏ qua yêu cầu resilience và availability | Xem test basis và mục tiêu cụ thể. |
| Không phân biệt test result với cleanup result | Một lỗi dọn dữ liệu che mất kết quả chức năng | Báo cáo hai kết quả riêng theo quy ước. |

## 14. Checklist phân loại và triage

### Trước khi chạy

- [ ] Mục tiêu test và phạm vi phụ thuộc đã được xác định.
- [ ] Build, cấu hình và endpoint đúng.
- [ ] Runner, mạng, dịch vụ và dữ liệu đáp ứng điều kiện vào.
- [ ] Có health/readiness check phù hợp.
- [ ] Có cách lưu log, trace và ID để điều tra.

### Khi test thất bại

- [ ] Đã lưu run ID, build, thời điểm, input và actual result.
- [ ] Đã xác định test thất bại ở setup, kết nối, thực thi, assertion hay cleanup.
- [ ] Đã kiểm tra runner, mạng, gateway, ứng dụng, phụ thuộc và dữ liệu theo phạm vi.
- [ ] Đã xác định sự cố có thuộc kịch bản cần kiểm tra hay không.
- [ ] Đã đối chiếu với oracle và điều kiện vào.
- [ ] Đã phân biệt sự kiện quan sát được với giả thuyết nguyên nhân.

### Khi chạy lại hoặc kết thúc

- [ ] Retry có giới hạn và không tạo side effect trùng.
- [ ] Không bỏ kết quả FAIL ban đầu khi rerun PASS.
- [ ] Dữ liệu và môi trường được khôi phục hoặc tạo mới.
- [ ] Kết luận PASS/FAIL/BLOCKED/INCONCLUSIVE có căn cứ.
- [ ] Bằng chứng defect được giữ lại khi cần.
- [ ] Cleanup và test result được ghi nhận riêng.

## 15. Bài tập thực hành

### Bài tập 1 — Phân biệt BLOCKED và FAIL

Một test kiểm tra công thức tính tổng đơn hàng. Database test không khởi động trước khi test chạy. Nên kết luận thế nào? Vì sao?

**Gợi ý tự đối chiếu:** BLOCKED vì điều kiện vào thiết yếu không đạt; test chưa thực thi được logic tính tổng. Khôi phục database và xác minh fixture trước khi chạy lại.

### Bài tập 2 — Hạ tầng là điều kiện hay đối tượng kiểm thử?

Test chủ động dừng một database replica để xác minh sản phẩm vẫn đọc dữ liệu từ replica khác. Nếu ứng dụng trả lỗi 500 dù replica còn lại hoạt động, nên phân loại thế nào?

**Gợi ý tự đối chiếu:** Đây là kịch bản kiểm tra khả năng chịu lỗi. Nếu yêu cầu quy định phải chuyển sang replica còn lại, phản hồi 500 là sai khác hành vi và có thể FAIL. Sự cố replica là điều kiện được tạo có chủ đích, không phải lý do tự động BLOCKED.

### Bài tập 3 — Xử lý flaky test

Một test tạo đơn FAIL do timeout ở lần đầu, PASS khi rerun. Bạn có thể xóa lần FAIL và đóng test không?

**Gợi ý tự đối chiếu:** Không. Lưu cả hai kết quả, xem log/trace, dữ liệu, tải và thời gian phụ thuộc. Xác định timeout là do runner, môi trường hay sản phẩm; nếu timeout là một phần yêu cầu thì cần đánh giá hành vi sản phẩm.

### Bài tập 4 — Xác định điểm quan sát

API trả 503 nhưng không có log từ ứng dụng. Hãy nêu ít nhất bốn bằng chứng cần thu thập để khoanh vùng.

**Gợi ý tự đối chiếu:** Gateway/upstream log; runner network/DNS/TLS; ứng dụng process/readiness và log; trạng thái phụ thuộc; trace/correlation ID; metric node/container. Nếu không có đủ bằng chứng, ghi INCONCLUSIVE và bổ sung khả năng quan sát.

### Bài tập 5 — Thiết kế test timeout thanh toán

Hãy nêu điều kiện đầu vào, cách tạo timeout có kiểm soát và ít nhất ba expected result cho test thanh toán.

**Gợi ý tự đối chiếu:** Dùng sandbox/mock được phê duyệt, đơn PENDING_PAYMENT, transaction ID và idempotency key riêng; mô phỏng phản hồi chậm quá deadline. Xác minh đơn không tự chuyển PAID khi chưa xác nhận; retry không tạo giao dịch trùng; khi có kết quả đối soát, trạng thái cuối nhất quán và người dùng nhận thông báo đúng.

## Ghi nhớ để áp dụng

Một test đỏ là tín hiệu cần điều tra, chưa phải kết luận nguyên nhân. Hãy xác định test thất bại ở đâu, điều kiện vào có đạt không, phụ thuộc có thuộc phạm vi không và sản phẩm có vi phạm oracle hay không. Thu thập bằng chứng theo lớp, giữ lại lần chạy đầu, kiểm soát retry và phân biệt BLOCKED, INCONCLUSIVE với FAIL.

Hạ tầng và sản phẩm có quan hệ chặt chẽ: sự cố hạ tầng ngoài phạm vi có thể làm test không hợp lệ, nhưng khả năng sản phẩm xử lý, suy giảm và phục hồi trước sự cố cũng là một phần chất lượng cần kiểm thử. Khi phạm vi, điều kiện và kỳ vọng được xác định rõ, nhóm có thể phân loại đúng sự cố, tái hiện có kiểm soát và cải thiện cả môi trường lẫn sản phẩm.
