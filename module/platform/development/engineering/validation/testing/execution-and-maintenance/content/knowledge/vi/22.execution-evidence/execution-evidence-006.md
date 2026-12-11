# Phân biệt dữ liệu quan sát được với suy đoán nguyên nhân

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, bằng chứng thực thi giúp nhóm xác định điều gì đã xảy ra trong một lần kiểm thử, điều kiện nào đi kèm sự kiện đó và cách tái hiện hoặc xác minh bản sửa. Khi một test thất bại, log có thể cho thấy một request trả về HTTP 500, một truy vấn vượt thời gian chờ hoặc một assertion không đạt. Những dữ kiện này là cơ sở điều tra; chúng chưa tự động chứng minh nguyên nhân gốc.

Một lỗi thường gặp trong phân tích là biến điều nhìn thấy thành kết luận quá sớm: “Database gây lỗi vì log có timeout”, “CI không ổn định vì test fail một lần”, hoặc “Bản sửa đã giải quyết defect vì lần chạy tiếp theo pass”. Các câu này có thể đúng, nhưng chỉ đáng tin khi có bằng chứng hỗ trợ và đã xem xét những cách giải thích khác.

Bài học này giúp phân biệt **dữ liệu quan sát được**, **diễn giải**, **giả thuyết** và **nguyên nhân đã được xác minh**. Mục tiêu là viết báo cáo kiểm thử chính xác, giảm kết luận sai và giúp người khác có thể kiểm tra lại lập luận.

## 1. Bốn mức độ của một kết luận

Khi đọc kết quả kiểm thử, hãy tách thông tin thành bốn mức:

1. **Quan sát (observation):** điều được ghi nhận trực tiếp từ lần chạy, chẳng hạn assertion mong đợi `200` nhưng nhận `500`, hoặc log ghi nhận kết nối bị timeout.
2. **Diễn giải (interpretation):** ý nghĩa có thể rút ra từ quan sát trong ngữ cảnh, chẳng hạn request không hoàn tất trong thời hạn cấu hình.
3. **Giả thuyết (hypothesis):** một lời giải thích có thể kiểm chứng, chẳng hạn pool kết nối database đã cạn khiến request không lấy được kết nối.
4. **Nguyên nhân đã xác minh (verified cause):** giả thuyết được hỗ trợ bởi bằng chứng độc lập và thử nghiệm có kiểm soát, đồng thời việc loại bỏ hoặc thay đổi yếu tố đó làm kết quả thay đổi theo dự đoán.

Các mức này không phải lúc nào cũng tiến tuần tự. Một giả thuyết có thể bị bác bỏ; nhiều giả thuyết có thể cùng tồn tại; hoặc bằng chứng hiện có chưa đủ để kết luận. Khi chưa xác minh được nguyên nhân, báo cáo nên ghi rõ “chưa xác định” và nêu dữ liệu còn thiếu.

| Mức | Ví dụ câu ghi nhận | Có thể khẳng định điều gì? |
|---|---|---|
| Quan sát | `GET /orders` trả HTTP 500 lúc 10:14:32 UTC | Request đó nhận phản hồi 500 theo log đã lưu |
| Diễn giải | Luồng lấy danh sách đơn hàng không hoàn thành thành công | Hành vi quan sát được không đáp ứng kết quả mong đợi |
| Giả thuyết | Database connection pool cạn khiến truy vấn không được thực thi | Có một hướng điều tra cần kiểm chứng |
| Nguyên nhân xác minh | Trace cho thấy request chờ pool; tăng giới hạn trong môi trường thử nghiệm và kiểm soát tải loại bỏ hiện tượng, còn tái tạo giới hạn cũ làm lỗi xuất hiện lại | Có bằng chứng hỗ trợ mối quan hệ nhân quả trong phạm vi thử nghiệm |

Không dùng từ “nguyên nhân gốc” chỉ vì một giả thuyết nghe hợp lý hoặc phù hợp với kinh nghiệm trước đây. Nếu bằng chứng chỉ hỗ trợ một phần, hãy giới hạn kết luận theo phạm vi đã kiểm tra.

## 2. Dữ liệu quan sát được gồm những gì?

Dữ liệu quan sát được là những dấu vết có thể truy xuất về lần chạy cụ thể. Chúng có thể được thu thập tự động hoặc ghi nhận bởi người thực hiện.

| Loại bằng chứng | Nội dung có thể quan sát | Điều cần giữ lại |
|---|---|---|
| Kết quả test | Pass/fail, assertion, expected/actual, test ID | Tên test, phiên bản test, report gốc |
| Log ứng dụng | Sự kiện, mức log, request ID, lỗi và stack trace | Timestamp, nguồn phát log, ngữ cảnh và thứ tự |
| Metric | CPU, RAM, latency, số kết nối, queue depth | Đơn vị, chu kỳ lấy mẫu, nguồn và phạm vi đo |
| Distributed trace | Span, thời gian, quan hệ giữa các service | Trace ID, span ID, parent, timestamp và trạng thái |
| HTTP/network capture | Request, response, status, header được phép lưu, thời gian kết nối | Endpoint, request ID, thời điểm và chính sách che dữ liệu |
| Screenshot/video | Trạng thái giao diện, thông báo lỗi, hành vi quan sát được | Test ID, thời điểm, browser và bước thực hiện |
| Artifact và cấu hình | Build, image, report, manifest, phiên bản dependency | Checksum hoặc định danh bất biến, commit và cấu hình liên quan |
| Dữ liệu môi trường | OS, runtime, worker, seed, timezone, locale | Nguồn lấy, thời điểm và phạm vi áp dụng |

Một số dữ liệu là phép đo trực tiếp; một số là kết quả tổng hợp hoặc biến đổi. Ví dụ, log một sự kiện là dấu vết của sự kiện được ghi, còn percentile p95 là giá trị được tính từ một tập mẫu theo phương pháp cụ thể. Cả hai đều hữu ích, nhưng cần nêu rõ nguồn và cách tạo ra chúng.

## 3. Phân biệt sự kiện, tương quan và quan hệ nhân quả

Hai sự kiện xảy ra gần nhau về thời gian không có nghĩa sự kiện này gây ra sự kiện kia. Nếu CPU tăng đồng thời với test fail, CPU cao có thể là nguyên nhân, hệ quả hoặc chỉ là một yếu tố cùng xuất hiện do tải nền.

Ví dụ: lúc 10:14, số request tăng, CPU tăng và một nhóm test trả về timeout. Có ít nhất một số cách giải thích:

- Tải request làm CPU bão hòa, khiến ứng dụng xử lý chậm.
- Một dependency bên ngoài phản hồi chậm, khiến request bị giữ lâu và số thread tăng.
- Một job khác chạy trên cùng runner gây cạnh tranh CPU.
- Một thay đổi gần đây làm tăng số lần retry, đồng thời làm tăng tải và thời gian xử lý.
- Đồng hồ hoặc cơ chế đo thời gian của một thành phần có sai lệch.

Để đánh giá quan hệ nhân quả, cần xem xét ít nhất:

- **Trình tự thời gian:** yếu tố được cho là nguyên nhân có xảy ra trước kết quả không? Thời gian ghi nhận giữa các hệ thống có đồng bộ không?
- **Cơ chế hợp lý:** có đường đi kỹ thuật cụ thể từ yếu tố đó đến lỗi không, ví dụ request giữ connection đến khi pool cạn?
- **Bằng chứng liên kết:** log, metric và trace có cùng request ID hoặc trace ID để nối sự kiện không?
- **Yếu tố gây nhiễu:** có tải nền, thay đổi cấu hình, job khác hoặc dependency khác cùng ảnh hưởng không?
- **Kiểm tra có kiểm soát:** khi thay đổi riêng yếu tố nghi ngờ, kết quả có thay đổi như dự đoán không?
- **Khả năng tái hiện:** có thể tạo lại hiện tượng trong điều kiện đã ghi nhận không?

Một quan hệ thời gian đúng là điều kiện cần cho nhiều loại nguyên nhân, nhưng chưa đủ để chứng minh nhân quả. Việc thay đổi một tham số rồi thấy test pass cũng chưa đủ nếu đồng thời môi trường, dữ liệu hoặc tải nền đã thay đổi.

## 4. Ví dụ: timeout có chứng minh database là nguyên nhân?

Giả sử test `should_list_orders` thất bại. Report ghi nhận:

```text
Test: should_list_orders
Expected status: 200
Actual status:   500
Request ID:      req-7f21
Observed at:     2026-12-11T03:14:32.410Z
Duration:        5002 ms
```

Log ứng dụng cùng thời điểm có dòng:

```text
WARN request=req-7f21 operation=listOrders
     message="database query deadline exceeded"
```

Những dữ liệu này chứng minh request nhận HTTP 500, mất khoảng năm giây và có một log cảnh báo về thời hạn truy vấn. Chúng chưa chứng minh database là nguyên nhân gốc. Có thể truy vấn chậm, pool hết kết nối, mạng đến database bị gián đoạn, query bị khóa hoặc timeout được đặt thấp hơn mức cần thiết.

Nhóm điều tra có thể thực hiện:

1. Tìm trace theo `req-7f21` để xem request mất thời gian ở span nào.
2. Đối chiếu metric pool connection, thời gian chờ lấy connection, query latency và số lock tại đúng khoảng thời gian.
3. Kiểm tra log database và trạng thái dịch vụ phụ trợ trong cùng lần chạy.
4. Tái hiện trên cùng commit, dữ liệu, cấu hình và tải đã ghi nhận.
5. Thay đổi riêng yếu tố được nghi ngờ trong môi trường thử nghiệm, chẳng hạn pool size hoặc query, rồi đo lại.
6. Nếu có thể, khôi phục điều kiện ban đầu để xác nhận lỗi xuất hiện lại.

Nếu trace cho thấy request chờ lấy connection gần hết thời hạn, metric cho thấy pool đã đạt giới hạn và việc tạo tải cạnh tranh tái hiện lỗi, giả thuyết pool cạn được hỗ trợ mạnh hơn. Nếu chỉ có log query timeout mà không có dữ liệu pool hoặc trace, báo cáo nên giữ kết luận ở mức “request gặp timeout trong thao tác database; nguyên nhân cụ thể chưa xác định”.

## 5. Chất lượng của một bằng chứng

Không phải mọi log hoặc screenshot đều có giá trị như nhau. Một bằng chứng hữu ích cần đáp ứng các đặc điểm sau:

### 5.1. Có nguồn gốc rõ ràng

Ghi rõ bằng chứng đến từ test runner, ứng dụng, database, proxy, browser hay người kiểm thử. Nêu phiên bản công cụ hoặc hệ thống tạo ra dữ liệu nếu nó ảnh hưởng đến cách diễn giải. Tránh chép lại thông tin qua nhiều lớp mà không giữ bản gốc.

### 5.2. Có thời gian và định danh liên kết

Dùng timestamp có timezone, tốt nhất lưu chuẩn UTC cho việc đối chiếu nhiều hệ thống. Ghi request ID, trace ID, test ID, run ID, commit SHA và worker ID. Nếu đồng hồ của runner và dịch vụ có thể lệch, ghi nhận sai lệch hoặc nguồn thời gian chuẩn.

### 5.3. Có ngữ cảnh đủ dùng

Một dòng lỗi riêng lẻ thường không đủ. Cần biết bước test trước đó, đầu vào, cấu hình, môi trường, trạng thái dữ liệu và sự kiện ngay trước/sau lỗi. Với metric, phải có đơn vị, chu kỳ lấy mẫu và phạm vi (process, container, host hay cluster).

### 5.4. Có thể kiểm tra tính toàn vẹn

Giữ report gốc, artifact bất biến hoặc checksum khi phù hợp. Tránh chỉnh sửa log gốc để làm cho dễ đọc; nếu cần trích lọc, giữ cả bản gốc hoặc ghi lại cách lọc. Nêu rõ dữ liệu đã được che, rút gọn hay chuyển đổi.

### 5.5. Có thể tái lập trong phạm vi xác định

Ghi commit, dependency, seed, lệnh, số worker, cấu hình và phiên bản dịch vụ đủ để người khác thử lại. Không phải lỗi nào cũng tái hiện được, đặc biệt lỗi phụ thuộc tải hoặc thời điểm, nhưng điều kiện đã thử và số lần thử cần được ghi nhận.

### 5.6. Có giới hạn được nêu rõ

Một screenshot chỉ cho thấy trạng thái giao diện tại thời điểm chụp, không cho biết chắc chắn request nào gây ra trạng thái đó nếu thiếu network log hoặc request ID. Một metric CPU trung bình mỗi phút có thể bỏ qua đỉnh ngắn vài giây. Báo cáo nên nêu những gì bằng chứng không thể chứng minh.

## 6. Thu thập bằng chứng trong quá trình thực thi

Nên thiết kế việc thu thập trước khi chạy test, đặc biệt với suite dài hoặc lỗi chập chờn. Thu thập sau khi lỗi xảy ra có thể bỏ lỡ dữ liệu tạm thời đã bị xoay vòng hoặc xóa.

Trước khi chạy, ghi nhận:

- Mã lần chạy, commit, branch, build ID và phiên bản test suite.
- Runner/worker, hệ điều hành, runtime, dependency, cấu hình và image dịch vụ.
- Seed dữ liệu, migration, fixture, timezone, locale và số worker.
- Lệnh thực thi, tham số, timeout và chính sách retry.
- Thời điểm bắt đầu và phiên bản của các dịch vụ phụ trợ.

Trong lúc chạy, thu thập:

- Kết quả từng test và expected/actual khi assertion thất bại.
- Log có cấu trúc với timestamp, severity, component và correlation ID.
- Metric cần thiết như CPU, RAM, latency, queue depth và connection pool.
- Trace hoặc network record cho luồng có nhiều service.
- Screenshot/video cho UI test ở bước quan trọng hoặc lúc lỗi.
- Sự kiện runner như job bị hủy, hết bộ nhớ, mất kết nối hoặc timeout.

Sau khi chạy, lưu report tổng hợp, log gốc, artifact, kết quả retry, danh sách test bị bỏ qua và trạng thái cleanup. Đảm bảo report tổng hợp liên kết đến bằng chứng chi tiết thay vì chỉ lưu một trạng thái pass/fail.

## 7. Không để việc thu thập bằng chứng làm thay đổi hành vi cần đo

Instrumentation có thể ảnh hưởng đến hệ thống. Log quá nhiều làm tăng I/O; trace sampling có thể bỏ qua request hiếm; screenshot/video làm chậm UI test; debug mode có thể thay đổi timeout hoặc lịch thực thi.

Để giảm tác động:

- Chọn mức log phù hợp, tránh ghi payload lớn ở mọi request.
- Dùng sampling có chủ đích và ghi rõ tỷ lệ lấy mẫu.
- Bật chế độ debug bổ sung khi điều tra, nhưng so sánh với lần chạy chuẩn để biết instrumentation có ảnh hưởng không.
- Ghi rõ thời điểm bắt đầu/kết thúc thu thập và cấu hình instrumentation.
- Tránh đặt breakpoint hoặc thêm sleep trong lần chạy dùng để đo hiệu năng.
- Nếu bật trace làm thay đổi tải, dùng cùng cấu hình trace khi so sánh các lần chạy.

Khi cần bằng chứng chi tiết cho một lỗi hiếm, có thể tăng mức quan sát trong lần tái hiện riêng. Không nên trộn kết quả đó với baseline hiệu năng mà không đánh dấu khác biệt.

## 8. Xây dựng và kiểm chứng giả thuyết

Một quy trình điều tra tốt bắt đầu từ nhiều giả thuyết cạnh tranh, không chỉ một lời giải thích ban đầu.

Ví dụ test chỉ fail trên CI:

| Giả thuyết | Bằng chứng cần tìm | Thử nghiệm phân biệt |
|---|---|---|
| Runner thiếu bộ nhớ | Memory peak, OOM event, container exit code | Chạy với giới hạn RAM khác nhưng giữ các điều kiện khác |
| Test phụ thuộc thứ tự | Lịch chạy, dữ liệu thay đổi, fixture dùng chung | Chạy test riêng và đảo thứ tự trong cùng môi trường |
| Dependency không đồng nhất | Lockfile, package manager, phiên bản thực tế | Cài sạch theo lockfile trên cả hai môi trường |
| Timeout do dịch vụ chậm | Trace, latency, service log và tải nền | Đo với dịch vụ ổn định hoặc tải được kiểm soát |
| Sai lệch timezone/locale | Environment manifest, timestamp và format | Chạy cùng test với timezone/locale được pin |

Thiết kế thử nghiệm nên thay đổi một yếu tố chính mỗi lần. Giữ nguyên commit, test, dữ liệu, dịch vụ và tải nền khi kiểm tra một giả thuyết. Nếu phải thay đổi nhiều yếu tố cùng lúc, kết quả có thể cho biết hệ thống hoạt động tốt hơn nhưng khó xác định yếu tố nào tạo ra khác biệt.

Khi có thể, sử dụng nhóm đối chứng hoặc lần chạy baseline. Ví dụ, chạy cùng test với giới hạn pool hiện tại và một giới hạn khác, giữ nguyên số request và dữ liệu. Lặp lại đủ số lần để phân biệt xu hướng với biến động ngẫu nhiên. Với lỗi hiếm, ghi nhận số lần thử và tỷ lệ quan sát thay vì tuyên bố lỗi đã biến mất sau một lần pass.

## 9. Sơ đồ từ quan sát đến kết luận

```mermaid
flowchart TD
    A[Test thất bại] --> B[Thu thập bằng chứng gốc]
    B --> C[Viết các quan sát có timestamp và ID]
    C --> D[Diễn giải trong ngữ cảnh]
    D --> E[Đưa ra nhiều giả thuyết]
    E --> F[Chọn bằng chứng phân biệt]
    F --> G[Thử nghiệm có kiểm soát]
    G --> H{Kết quả hỗ trợ giả thuyết?}
    H -->|Không| I[Bác bỏ hoặc điều chỉnh giả thuyết]
    I --> E
    H -->|Có nhưng chưa đủ| J[Thu thập thêm bằng chứng]
    J --> F
    H -->|Có và tái hiện được| K[Giới hạn phạm vi kết luận]
    K --> L[Ghi nguyên nhân đã xác minh và điều kiện]
    L --> M[Xác minh bản sửa bằng test hồi quy]
```

Sơ đồ nhấn mạnh rằng kết luận phải theo sau quá trình kiểm chứng. Nếu không đủ dữ liệu để phân biệt các giả thuyết, kết quả đúng là “chưa xác định”, kèm bước tiếp theo cần thực hiện.

## 10. Mẫu ghi nhận quan sát và giả thuyết

Khi tạo defect hoặc báo cáo sự cố kiểm thử, tách riêng phần dữ kiện và phần suy luận. Có thể dùng mẫu sau:

```markdown
## Thông tin lần chạy
- Run ID:
- Commit SHA:
- Test ID / suite:
- Runner / OS / runtime:
- Dependency / service versions:
- Command and parameters:
- Seed / worker / timezone:

## Kết quả quan sát được
- Expected:
- Actual:
- Timestamp (UTC):
- Request ID / Trace ID:
- Log, report, screenshot or artifact:

## Diễn giải
- Hành vi nào không đáp ứng yêu cầu?
- Bằng chứng nào hỗ trợ diễn giải này?

## Giả thuyết nguyên nhân
- Giả thuyết A:
- Giả thuyết B:
- Bằng chứng còn thiếu:

## Kiểm chứng
- Yếu tố thay đổi:
- Điều kiện được giữ nguyên:
- Số lần thử và kết quả:
- Giả thuyết được hỗ trợ / bác bỏ:

## Kết luận và giới hạn
- Nguyên nhân đã xác minh hoặc chưa xác định:
- Phạm vi môi trường đã kiểm tra:
- Rủi ro còn lại:
- Bước tiếp theo / owner:
```

Ví dụ cách viết tốt:

> Quan sát: trong 3/20 lần chạy trên runner Linux, test `create_invoice` nhận HTTP 503 sau khoảng 5 giây. Cả ba lần có cùng mã lỗi dịch vụ và request ID riêng; trace cho thấy span gọi payment sandbox kết thúc với timeout. Giả thuyết hiện tại: payment sandbox phản hồi chậm. Chưa đủ bằng chứng để kết luận đây là nguyên nhân duy nhất vì chưa đối chiếu tải của runner và lịch sử sandbox. Bước tiếp theo: chạy lại với cùng commit và seed, đồng thời đối chiếu trace phía sandbox.

Ví dụ này giữ được điều quan sát, tần suất, phạm vi và giả thuyết, đồng thời nói rõ phần chưa biết. Nó giúp người nhận tiếp tục điều tra mà không phải tháo gỡ một kết luận đã bị khẳng định quá mức.

## 11. Tránh các lỗi suy luận thường gặp

| Lỗi suy luận | Vì sao không đáng tin | Cách viết hoặc kiểm chứng tốt hơn |
|---|---|---|
| Tương quan bị coi là nguyên nhân | Hai sự kiện có thể cùng do yếu tố thứ ba gây ra | Tìm cơ chế, trace liên kết và thử nghiệm phân biệt |
| Một lần pass chứng minh đã sửa | Lỗi có thể chập chờn hoặc điều kiện gây lỗi không xuất hiện | Lặp lại với điều kiện tái hiện và chạy regression liên quan |
| Một lần fail chứng minh test flaky | Có thể là defect tái hiện ổn định hoặc lỗi hạ tầng | Lặp lại, cố định đầu vào và phân loại theo bằng chứng |
| Log không có dòng lỗi nghĩa là không có lỗi | Log có thể thiếu, bị sampling, lọc hoặc mất khi job kết thúc | Kiểm tra cấu hình thu thập, report, trace và nguồn khác |
| Stack trace chỉ ra nguyên nhân gốc | Stack trace thường chỉ vị trí lỗi được phát hiện | Theo dõi luồng dữ liệu và dependency trước điểm lỗi |
| Test pass trên máy cá nhân nghĩa là CI sai | Môi trường, dữ liệu và tải có thể khác nhau | So sánh manifest và tái hiện trên cùng commit/cấu hình |
| Retry pass nghĩa là lỗi đã hết | Retry có thể chỉ gặp điều kiện thuận lợi hơn | Lưu lần đầu, tỷ lệ retry và điều kiện từng lần chạy |
| Tăng timeout giải quyết defect | Có thể che deadlock, tải quá mức hoặc hiệu năng suy giảm | Đo thời gian từng bước và tìm điểm chờ thực tế |

Tránh dùng ngôn ngữ tuyệt đối như “chắc chắn”, “luôn luôn” hoặc “nguyên nhân duy nhất” khi bằng chứng chỉ bao phủ một số lần chạy hoặc một môi trường. Dùng phạm vi cụ thể: “trong 20 lần chạy trên runner X”, “ở commit Y”, “với seed Z” hoặc “trong khoảng thời gian quan sát”.

## 12. Bảo vệ dữ liệu và tính toàn vẹn của bằng chứng

Bằng chứng kiểm thử có thể chứa token, cookie, email, dữ liệu khách hàng, truy vấn SQL hoặc thông tin nội bộ. Thu thập đủ để điều tra nhưng phải tuân theo chính sách bảo mật và thời hạn lưu trữ.

- Che hoặc loại bỏ secret, authorization header, session cookie và thông tin cá nhân trước khi chia sẻ report.
- Dùng dữ liệu tổng hợp hoặc đã được xử lý phù hợp trong môi trường kiểm thử.
- Giới hạn quyền truy cập artifact và log theo vai trò; không để report nhạy cảm ở nơi công khai.
- Giữ bản gốc theo chính sách khi cần điều tra; ghi lại mọi thao tác lọc hoặc biến đổi dữ liệu.
- Dùng checksum hoặc định danh artifact khi cần chứng minh file không bị thay đổi.
- Thiết lập thời hạn lưu và quy trình xóa phù hợp với mục đích kiểm thử.

Không chỉnh sửa timestamp, nội dung log hoặc kết quả test để làm bằng chứng trông nhất quán hơn. Nếu cần loại bỏ dữ liệu nhạy cảm, tạo bản đã che và ghi rõ đây là bản đã xử lý.

## 13. Đưa bằng chứng vào quản lý defect và kiểm thử hồi quy

Một defect tốt cần có đủ thông tin để người khác xác nhận hành vi lỗi. Phần mô tả nên chỉ rõ điều kiện, bước tái hiện, kết quả mong đợi, kết quả thực tế và bằng chứng. Phần nguyên nhân nên được cập nhật theo mức độ xác minh, tránh ghi giả thuyết như sự thật.

Khi sửa defect:

1. Tạo test hồi quy tái hiện hành vi sai trước khi sửa nếu có thể.
2. Lưu bằng chứng thất bại ban đầu và điều kiện tái hiện.
3. Thực hiện bản sửa và chạy lại đúng test đã thất bại.
4. Chạy các test liên quan để kiểm tra tác động phụ.
5. Chạy trên môi trường CI mục tiêu và giữ report gắn với commit sửa lỗi.
6. Cập nhật nguyên nhân đã xác minh, giới hạn và bằng chứng xác nhận trong defect.

Nếu không thể tái hiện lại lỗi ban đầu, ghi rõ điều kiện đã thử và lý do chưa thể xác minh. Không đóng defect chỉ dựa trên việc test hiện tại pass trong một môi trường khác với môi trường từng phát hiện lỗi.

## 14. Checklist đánh giá một kết luận kiểm thử

- [ ] Đã phân biệt dữ liệu quan sát, diễn giải, giả thuyết và nguyên nhân xác minh.
- [ ] Mỗi quan sát quan trọng có nguồn, timestamp và định danh liên kết.
- [ ] Có đủ ngữ cảnh: commit, test, môi trường, cấu hình, dữ liệu và tài nguyên.
- [ ] Metric có đơn vị, chu kỳ lấy mẫu và phạm vi đo.
- [ ] Bằng chứng gốc được giữ hoặc có ghi chú về việc lọc/che dữ liệu.
- [ ] Đã xem xét ít nhất một cách giải thích thay thế hợp lý.
- [ ] Thử nghiệm kiểm chứng thay đổi yếu tố có chủ đích và giữ các yếu tố khác ổn định.
- [ ] Số lần thử, retry và kết quả thất bại ban đầu được lưu lại.
- [ ] Phạm vi kết luận phù hợp với môi trường và số lần đã kiểm tra.
- [ ] Nguyên nhân chưa rõ được ghi là chưa xác định, kèm dữ liệu còn thiếu.
- [ ] Bằng chứng được bảo vệ và có thể truy vết từ defect đến run/artifact.
- [ ] Bản sửa được xác minh bằng test hồi quy và pipeline phù hợp.

Chất lượng của một báo cáo kiểm thử phụ thuộc vào việc người đọc có thể phân biệt điều đã quan sát với điều người viết đang suy luận. Khi nhóm lưu bằng chứng có nguồn gốc, ngữ cảnh và khả năng tái hiện, rồi kiểm chứng giả thuyết bằng thử nghiệm có kiểm soát, kết luận về defect sẽ chính xác hơn và quyết định bảo trì test suite có cơ sở rõ ràng.
