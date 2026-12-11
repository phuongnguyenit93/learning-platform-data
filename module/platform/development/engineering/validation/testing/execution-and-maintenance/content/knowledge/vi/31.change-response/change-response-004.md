# Chạy song song hành vi cũ và mới trong giai đoạn chuyển tiếp

Khi thay thế một service, thuật toán, API hoặc luồng nghiệp vụ, chuyển đổi trực tiếp từ hành vi cũ sang hành vi mới có thể tạo rủi ro lớn. Một lỗi tương thích hoặc khác biệt nghiệp vụ chỉ xuất hiện khi có dữ liệu thực tế có thể làm gián đoạn người dùng ngay sau cutover. Chạy song song hành vi cũ và mới trong một giai đoạn chuyển tiếp giúp nhóm quan sát kết quả của phiên bản mới, so sánh với hành vi đang phục vụ và thu thập bằng chứng trước khi chuyển quyền xử lý chính thức.

Kỹ thuật này thường được gọi là shadow execution, shadow traffic, dual-run hoặc parallel run tùy cách triển khai. Điểm chung là hai đường xử lý cùng nhận đầu vào tương đương trong một khoảng thời gian. Tuy nhiên, chỉ một đường thường được phép tạo tác động chính thức lên hệ thống. Muốn kết quả so sánh có ý nghĩa, nhóm phải kiểm soát dữ liệu đầu vào, side effect, thứ tự xử lý, độ trễ, sai khác hợp lệ và cách xử lý khi hai phiên bản không đồng thuận.

## 1. Mục tiêu của chạy song song

Chạy song song giúp kiểm tra hành vi mới trong điều kiện gần thực tế trước khi thay thế hành vi cũ. Mục tiêu có thể gồm:

- Xác nhận phiên bản mới trả kết quả tương đương với phiên bản hiện tại đối với các trường hợp cần giữ nguyên hành vi.
- Phát hiện khác biệt nghiệp vụ có chủ đích hoặc ngoài dự kiến.
- Đo hiệu năng, độ trễ, tỷ lệ lỗi và mức sử dụng tài nguyên của đường xử lý mới.
- Kiểm tra khả năng tương thích dữ liệu, schema, API và dependency.
- Đánh giá hành vi với các trường hợp hiếm mà test dữ liệu tổng hợp chưa bao phủ.
- Tạo bằng chứng đủ tin cậy để quyết định cutover, tiếp tục thử nghiệm hoặc rollback.

Chạy song song không tự chứng minh phiên bản mới đúng. Hai phiên bản có thể cùng trả kết quả sai do dùng chung dữ liệu lỗi hoặc cùng hiểu sai yêu cầu. Vì vậy, so sánh giữa hai phiên bản cần kết hợp với oracle độc lập như yêu cầu nghiệp vụ, invariant dữ liệu, hợp đồng API, kiểm thử hồi quy và kiểm tra thủ công có mục tiêu.

## 2. Phân biệt shadow run, dual-run và traffic splitting

Các kiểu triển khai có mức rủi ro và ý nghĩa khác nhau. Cần gọi đúng tên để mọi người hiểu đường nào đang có quyền tạo tác động.

| Kiểu chạy | Cách hoạt động | Đường tạo kết quả chính thức | Mục đích |
|---|---|---|---|
| Shadow execution | Sao chép đầu vào sang phiên bản mới; kết quả mới chỉ được quan sát | Phiên bản cũ | Kiểm tra phiên bản mới mà không ảnh hưởng phản hồi người dùng |
| Parallel computation | Cả hai phiên bản tính kết quả từ cùng đầu vào; kết quả mới được so sánh | Thường là phiên bản cũ | So sánh logic, thuật toán hoặc quyết định |
| Dual-write | Cả hai đường cùng ghi vào hệ thống đích hoặc hai kho dữ liệu | Phải quy định rõ nguồn dữ liệu chuẩn | Chuyển đổi hệ thống lưu trữ hoặc đồng bộ dữ liệu; rủi ro cao hơn |
| Traffic splitting | Chia các request thật giữa phiên bản cũ và mới theo tỷ lệ | Phiên bản nhận request | Canary hoặc chuyển dần lưu lượng |
| Blue-green cutover | Chuẩn bị môi trường mới song song, sau đó chuyển traffic | Môi trường đang được route tới | Chuyển đổi có khả năng quay lại môi trường trước |

Shadow run thường phù hợp khi muốn đánh giá hành vi mới mà chưa để nó trả kết quả cho người dùng. Traffic splitting là một bước khác: một phần người dùng thực sự nhận phản hồi từ phiên bản mới. Dual-write có thể cần thiết trong một số migration dữ liệu nhưng không nên coi là shadow mode an toàn vì cả hai đường đều có side effect.

## 3. Mô hình kiến trúc cơ bản

Một mô hình shadow phổ biến là giữ phiên bản cũ làm đường xử lý chính, đồng thời sao chép đầu vào sang phiên bản mới ở chế độ quan sát. Kết quả mới được lưu để so sánh nhưng không thay đổi phản hồi chính.

```mermaid
flowchart TD
    A[Request hoặc sự kiện đầu vào] --> B[Router / event dispatcher]
    B --> C[Phiên bản cũ - primary]
    B --> D[Phiên bản mới - shadow]
    C --> E[Phản hồi hoặc side effect chính thức]
    D --> F[Kết quả shadow]
    E --> G[Comparison / audit]
    F --> G
    G --> H[Metrics, diff và báo cáo]
```

Đường shadow nên được tách quyền và tài nguyên ở mức phù hợp. Nếu phiên bản mới ghi trực tiếp vào database, gửi email, tạo thanh toán hoặc phát sự kiện downstream, việc nhân đôi request có thể tạo tác động kép. Cần chặn hoặc giả lập các side effect đó, hoặc định tuyến chúng vào vùng dữ liệu riêng chỉ dùng để kiểm tra.

Một thiết kế tốt xác định rõ:

- Nguồn đầu vào nào được sao chép và tại thời điểm nào.
- Có giữ nguyên payload, header, identity, correlation ID và thứ tự sự kiện không.
- Phiên bản nào có quyền trả kết quả và ghi dữ liệu chính thức.
- Kết quả shadow được lưu ở đâu, ai có quyền truy cập và giữ trong bao lâu.
- Cách xử lý khi đường shadow chậm, lỗi hoặc làm tăng tải.
- Cơ chế dừng shadow ngay khi có rủi ro.

## 4. Chọn đầu vào đại diện và bảo đảm tính tương đương

So sánh chỉ có giá trị nếu hai phiên bản xử lý đầu vào tương đương. Có thể sao chép request, event, lệnh nghiệp vụ hoặc snapshot dữ liệu. Cần lưu ý các yếu tố có thể làm thay đổi kết quả:

- Payload và phiên bản schema.
- Identity, role, tenant và quyền truy cập.
- Header, locale, timezone, feature flag và cấu hình.
- Thời điểm nhận, timestamp nghiệp vụ và thứ tự sự kiện.
- Trạng thái dữ liệu tại thời điểm xử lý.
- Dependency, cache, external service và phiên bản model/rule.
- Random seed, đồng hồ hệ thống và các yếu tố không xác định.

Nếu hai phiên bản đọc trạng thái dữ liệu ở hai thời điểm khác nhau, khác biệt đầu ra có thể đến từ thay đổi dữ liệu chứ không phải logic. Với phép so sánh cần tính chính xác cao, hãy dùng snapshot nhất quán, event log có thứ tự hoặc một bản sao dữ liệu có thể tái lập.

Đối với event-driven system, cần xem xét thứ tự, retry, duplicate delivery và idempotency. Nếu một event được gửi hai lần hoặc đến sai thứ tự ở một đường, kết quả khác biệt có thể không phản ánh logic xử lý đơn thuần.

## 5. Kiểm soát side effect để không tạo tác động kép

Đây là yêu cầu an toàn quan trọng nhất khi chạy song song. Phiên bản shadow thường chỉ cần tính toán và tạo bằng chứng; nó không nên vô tình thực hiện các hành động mà phiên bản chính đã thực hiện.

Các side effect cần rà soát:

| Side effect | Rủi ro khi nhân đôi | Biện pháp kiểm soát |
|---|---|---|
| Ghi database | Bản ghi trùng, cập nhật trạng thái hai lần | Dùng database/schema riêng, transaction rollback hoặc adapter giả lập |
| Thanh toán/hoàn tiền | Giao dịch thật bị tạo hai lần | Không gọi payment provider từ shadow; dùng sandbox hoặc stub |
| Email/SMS/push | Người dùng nhận thông báo lặp | Tắt sender hoặc chuyển sang sink chỉ lưu nội dung |
| Phát event/message | Downstream xử lý cùng nghiệp vụ hai lần | Chặn publish hoặc dùng broker/topic shadow riêng |
| Gọi API bên thứ ba | Tạo giao dịch, tiêu hao quota hoặc gây chi phí | Mock/stub, sandbox hoặc allowlist endpoint an toàn |
| Tạo file/export | File trùng hoặc ghi đè | Dùng namespace riêng theo run/version |
| Audit log/analytics | Đếm sự kiện hai lần | Gắn nhãn shadow và lọc khỏi báo cáo nghiệp vụ chính |

Không dựa vào một cờ cấu hình chung nếu mọi lớp trong ứng dụng không thực sự tôn trọng cờ đó. Hãy kiểm tra các adapter và đường gọi side effect ở từng thành phần. Có thể dùng dependency injection để thay adapter thật bằng adapter ghi nhận vào sink trong shadow mode.

Idempotency key hữu ích để ngăn một thao tác bị thực hiện lặp, nhưng không phải lý do để gửi mọi request qua cả hai phiên bản. Key phải được thiết kế theo ngữ nghĩa nghiệp vụ và dùng nhất quán giữa các retry; key sai có thể chặn cả giao dịch hợp lệ hoặc vẫn cho phép tác động kép.

## 6. Chuẩn hóa và so sánh kết quả

Kết quả của hai phiên bản không phải lúc nào cũng giống hệt từng byte. Có thể có timestamp, thứ tự field, ID nội bộ, số thực hoặc metadata khác nhau dù ý nghĩa nghiệp vụ tương đương. Cần xây dựng quy tắc canonicalization trước khi so sánh.

Các bước gợi ý:

1. Chọn các field có ý nghĩa nghiệp vụ và loại metadata không ổn định khỏi phép so sánh.
2. Chuẩn hóa thứ tự collection nếu thứ tự không phải một phần của hợp đồng.
3. Chuẩn hóa timestamp về timezone và độ chính xác đã thống nhất.
4. Dùng tolerance cho số thực nếu yêu cầu cho phép sai số; không dùng tolerance để che sai lệch nghiệp vụ.
5. So sánh invariant như tổng tiền, số lượng, trạng thái, quyền và quan hệ dữ liệu.
6. Phân loại diff thành expected, unexpected, inconclusive hoặc comparison error.

Ví dụ một báo cáo diff:

| Field | Phiên bản cũ | Phiên bản mới | Phân loại |
|---|---|---|---|
| `status` | `CONFIRMED` | `CONFIRMED` | Match |
| `total` | 125000 | 125000 | Match |
| `updatedAt` | 10:15:02.120Z | 10:15:02.141Z | Bỏ qua chênh lệch timestamp trong tolerance đã duyệt |
| `taxCode` | `TX-01` | `TX-02` | Unexpected diff cần điều tra |

Không chỉ lưu tổng số diff. Giữ mẫu diff có thể điều tra, request/event ID, phiên bản xử lý, timestamp và liên kết log. Nếu kết quả quá lớn, lưu bản đầy đủ ở kho artifact có quyền truy cập phù hợp và chỉ hiển thị summary trong dashboard.

## 7. Định nghĩa tiêu chí chấp nhận trước khi chạy

Không nên quyết định phiên bản mới đạt chỉ vì phần lớn kết quả trùng. Tiêu chí phải dựa trên rủi ro và hợp đồng nghiệp vụ, đồng thời được thống nhất trước khi quan sát số liệu.

Ví dụ tiêu chí:

- 100% invariant dữ liệu quan trọng phải khớp.
- Không có sai khác về quyền truy cập hoặc tenant isolation.
- Unexpected diff dưới ngưỡng đã xác định cho field không trọng yếu.
- Tỷ lệ lỗi của phiên bản mới không vượt ngưỡng cho phép.
- p95/p99 latency và resource usage nằm trong ngân sách.
- Shadow processing không làm tăng latency phản hồi của primary ngoài giới hạn.
- Không phát sinh side effect thật từ phiên bản shadow.
- Các khác biệt đã biết đều có ticket, owner và quyết định chấp nhận.

Ngưỡng phải phân biệt lỗi nghiêm trọng với sai khác định dạng vô hại. Một diff duy nhất trong trường phân quyền có thể nghiêm trọng hơn hàng nghìn diff timestamp. Vì vậy, dùng rule theo field hoặc loại nghiệp vụ, không chỉ dùng tỷ lệ match chung.

## 8. Kiểm soát tải, độ trễ và lỗi của đường shadow

Shadow traffic làm tăng tải lên hệ thống mới và có thể làm tăng tải lên nguồn dữ liệu hoặc hạ tầng dùng chung. Nếu sao chép 100% request mà không giới hạn, phiên bản mới có thể tạo tải gần bằng primary. Cần tính capacity và có cơ chế giới hạn.

Các biện pháp:

- Bắt đầu với một tỷ lệ traffic nhỏ hoặc một tập request được chọn.
- Giới hạn concurrency, queue depth, request rate và thời gian xử lý shadow.
- Dùng timeout độc lập; shadow timeout không được kéo dài phản hồi primary.
- Có backpressure và drop policy rõ ràng khi hàng đợi đầy.
- Theo dõi CPU, memory, connection pool, network và database load.
- Có circuit breaker hoặc kill switch để ngừng shadow khi vượt ngưỡng.
- Không retry vô hạn các request shadow bị lỗi.

Nếu mục tiêu là đo năng lực tải đầy đủ, cần thiết kế load test riêng. Shadow traffic trên production thường bị giới hạn bởi quyền, dữ liệu và tác động; không mặc định nó thay thế được benchmark hoặc performance test có kiểm soát.

## 9. Bảo mật và quyền riêng tư khi sao chép traffic

Request thật có thể chứa dữ liệu cá nhân, token, thông tin thanh toán hoặc dữ liệu khách hàng. Sao chép traffic sang hệ thống mới đồng nghĩa mở rộng nơi dữ liệu được xử lý và lưu trữ.

Trước khi bật shadow:

- Xác định loại dữ liệu được sao chép và mục đích xử lý.
- Loại bỏ hoặc token hóa secret và dữ liệu không cần thiết.
- Áp dụng cùng hoặc cao hơn mức kiểm soát truy cập và mã hóa phù hợp.
- Giới hạn log, diff và artifact theo vai trò; thiết lập retention rõ ràng.
- Không gửi dữ liệu nhạy cảm tới môi trường sandbox hoặc nhà cung cấp ngoài nếu chưa được phép.
- Ghi audit về ai bật/tắt shadow, phạm vi traffic và nơi lưu kết quả.
- Xác định cách xóa dữ liệu shadow khi kết thúc giai đoạn chuyển tiếp.

Nếu không thể sao chép dữ liệu thật một cách phù hợp, hãy dùng dữ liệu đã khử nhận dạng hoặc dữ liệu tổng hợp có phân bố đại diện. Cần kiểm tra xem việc khử nhận dạng có làm thay đổi quan hệ hoặc phân bố dữ liệu quan trọng cho logic hay không.

## 10. Quan sát và truy vết hai đường xử lý

Mỗi request hoặc event cần có correlation ID dùng chung giữa đường cũ, đường mới và bộ so sánh. Thêm metadata về phiên bản và chế độ thực thi để phân biệt log primary với shadow.

Thông tin nên lưu:

- Correlation/request/event ID và thời điểm đầu vào.
- Phiên bản cũ/mới, commit hoặc artifact digest.
- Mode: primary, shadow, canary hoặc comparison.
- Thời gian xử lý từng đường, queue delay và timeout.
- Kết quả, error class và loại diff.
- Tài nguyên sử dụng và số request bị drop hoặc sampling.
- ID artifact/log/trace để điều tra chi tiết.

Dashboard nên tách metrics của shadow khỏi traffic nghiệp vụ chính. Nếu gộp request shadow vào throughput hoặc error rate của production, số liệu vận hành sẽ bị sai. Cần có tag riêng và quy tắc loại trừ rõ ràng cho báo cáo nghiệp vụ.

## 11. Các giai đoạn chuyển tiếp

Một kế hoạch triển khai an toàn thường đi qua nhiều giai đoạn. Không cần chuyển sang traffic splitting ngay sau một vài lần so sánh đạt.

| Giai đoạn | Hoạt động | Điều kiện chuyển bước |
|---|---|---|
| 1. Offline replay | Chạy phiên bản mới trên bộ request/event đã lưu hoặc dữ liệu tổng hợp | Không có lỗi nghiêm trọng; diff được phân loại |
| 2. Shadow nhỏ | Sao chép một tỷ lệ traffic giới hạn, không tạo side effect thật | Tài nguyên ổn định, không có diff nghiêm trọng chưa giải thích |
| 3. Shadow mở rộng | Tăng dần tỷ lệ hoặc độ đa dạng đầu vào | Tiêu chí match, latency, error và privacy đạt |
| 4. Canary | Một phần traffic nhận phản hồi từ phiên bản mới | User-facing metrics và business invariants đạt ngưỡng |
| 5. Cutover | Chuyển phần lớn hoặc toàn bộ traffic sang phiên bản mới | Có phê duyệt, quan sát đủ lâu và rollback sẵn sàng |
| 6. Stabilization | Theo dõi sau cutover, giữ đường quay lại trong thời hạn quy định | Không còn điều kiện rollback và dữ liệu đã ổn định |

Offline replay giúp kiểm tra logic mà không tác động hệ thống đang chạy, nhưng không thể tái hiện đầy đủ timing, concurrency hoặc trạng thái dependency thực. Shadow trên traffic thật bổ sung bằng chứng nhưng cần kiểm soát dữ liệu và tải. Canary đánh giá phản hồi thực tế của một nhóm người dùng và có rủi ro cao hơn shadow.

## 12. Kế hoạch cutover và rollback

Trước cutover, nhóm cần xác định cách chuyển traffic, nguồn dữ liệu chuẩn và cách quay lại. Với migration dữ liệu, cần xác định schema compatibility, dual-read/dual-write nếu có, thứ tự migration và cách xử lý dữ liệu phát sinh trong giai đoạn chuyển tiếp.

Kế hoạch cutover nên trả lời:

- Ai có quyền phê duyệt và thực hiện chuyển traffic?
- Chuyển theo tỷ lệ, tenant, vùng hay toàn bộ hệ thống?
- Metrics nào được quan sát trong và sau cutover?
- Ngưỡng nào kích hoạt dừng rollout hoặc rollback?
- Feature flag, router hoặc DNS được khôi phục bằng thao tác nào?
- Dữ liệu đã ghi bởi phiên bản mới có tương thích với phiên bản cũ không?
- Có cần backfill, reverse migration hoặc reconciliation không?
- Ai trực theo dõi và kênh liên lạc khi xảy ra sự cố?

Rollback ứng dụng không đồng nghĩa rollback dữ liệu. Nếu phiên bản mới ghi schema mà phiên bản cũ không đọc được, quay lại binary cũ có thể làm hệ thống ngừng hoạt động. Thiết kế migration theo hướng tương thích ngược trong thời gian chuyển tiếp, hoặc có kế hoạch phục hồi dữ liệu được kiểm chứng trước.

## 13. Ví dụ triển khai shadow cho API

Giả sử nhóm thay thế API tính phí đơn hàng. API cũ vẫn trả kết quả cho client; API mới nhận bản sao request để tính kết quả và lưu diff. Pseudocode sau minh họa cách tách đường chính và shadow:

```python
def handle_quote(request, old_service, new_service, diff_store, executor):
    # Đường cũ tiếp tục quyết định phản hồi chính thức.
    old_result = old_service.calculate(request)

    # Sao chép đầu vào đã được làm sạch; không cho shadow ghi side effect thật.
    shadow_input = sanitize_for_shadow(request)
    executor.submit(
        compare_shadow,
        shadow_input,
        new_service,
        old_result,
        diff_store,
        request.correlation_id,
    )

    return old_result


def compare_shadow(request, new_service, old_result, diff_store, correlation_id):
    try:
        new_result = new_service.calculate_read_only(request)
        diff = normalize_and_compare(old_result, new_result)
        diff_store.write({
            "correlation_id": correlation_id,
            "result": diff,
        })
    except Exception as error:
        record_shadow_error(correlation_id, classify(error))
```

Đây là pseudocode, không phải triển khai production hoàn chỉnh. Trong hệ thống thực cần giới hạn queue/concurrency, timeout, xử lý lỗi submit, redaction, retention và bảo đảm `calculate_read_only` không phát side effect. Nếu tác vụ shadow bị lỗi, đường primary vẫn phải có hành vi được xác định; không để lỗi shadow làm hỏng phản hồi chính.

## 14. Kiểm thử và xác minh trước khi tăng phạm vi

Trước khi mở rộng shadow traffic hoặc cutover, cần kiểm tra cả logic so sánh lẫn cơ chế vận hành:

- Test cùng đầu vào được gửi tới đúng hai phiên bản.
- Correlation ID được giữ xuyên suốt hai đường.
- Shadow không tạo side effect thật.
- Timeout, exception hoặc queue đầy ở shadow không ảnh hưởng primary.
- Diff được chuẩn hóa và phân loại đúng.
- Sampling không làm mất các trường hợp rủi ro cao cần so sánh.
- Metrics shadow được tách khỏi metrics nghiệp vụ chính.
- Kill switch dừng được shadow nhanh chóng.
- Log và artifact đủ để tái hiện diff.
- Cutover/rollback đã được diễn tập trong môi trường phù hợp.

Nên tạo bộ test chứa các trường hợp expected match, expected diff, unexpected diff, timeout, lỗi dependency, dữ liệu thiếu, thứ tự event thay đổi và side effect bị chặn. Với migration dữ liệu, kiểm tra count, checksum, invariant và khả năng đọc/ghi tương thích ở cả hai phiên bản.

## 15. Các sai lầm thường gặp

- **Cho cả hai phiên bản ghi dữ liệu thật:** gây duplicate transaction, notification hoặc event.
- **So sánh raw output:** tạo nhiều diff vô nghĩa do timestamp, thứ tự hoặc ID không ổn định.
- **Chỉ xem tỷ lệ match tổng:** che giấu một số ít diff nghiêm trọng ở quyền hoặc tiền tệ.
- **Không giới hạn tải shadow:** làm quá tải database hoặc dependency dùng chung.
- **Để shadow ảnh hưởng latency primary:** làm xấu trải nghiệm dù người dùng không nhận kết quả mới.
- **Không lưu correlation ID:** không thể ghép hai kết quả của cùng đầu vào.
- **Dùng traffic thật mà không đánh giá dữ liệu:** mở rộng quyền truy cập và lưu trữ dữ liệu nhạy cảm.
- **Cutover khi chưa có rollback dữ liệu:** binary cũ có thể không đọc được dữ liệu mới.
- **Coi shadow match là bằng chứng duy nhất:** hai phiên bản có thể cùng sai theo một cách.
- **Giữ shadow vô thời hạn:** tạo chi phí hạ tầng và rủi ro dữ liệu mà không có quyết định kết thúc.

## 16. Checklist vận hành chạy song song

- [ ] Mục tiêu và kiểu chạy (shadow, parallel computation, dual-write hay traffic splitting) được xác định rõ.
- [ ] Phiên bản cũ là nguồn kết quả chính trong giai đoạn shadow.
- [ ] Đầu vào, identity, schema, timestamp và thứ tự được kiểm soát.
- [ ] Side effect của phiên bản shadow bị chặn, giả lập hoặc chuyển sang sink riêng.
- [ ] Có correlation ID chung và nhãn phân biệt primary/shadow.
- [ ] Quy tắc canonicalization, expected diff và unexpected diff được thống nhất.
- [ ] Tiêu chí chấp nhận về correctness, latency, error và resource đã xác định trước.
- [ ] Có giới hạn tải, timeout, backpressure, sampling và kill switch.
- [ ] Dữ liệu được bảo vệ, redaction và retention được phê duyệt.
- [ ] Dashboard tách metrics shadow khỏi metrics nghiệp vụ chính.
- [ ] Có giai đoạn offline replay, shadow, canary và stabilization phù hợp.
- [ ] Cutover có owner, phê duyệt, ngưỡng rollback và kế hoạch dữ liệu.
- [ ] Đã kiểm thử side effect, lỗi shadow, diff và rollback.
- [ ] Có ngày kết thúc shadow và tiêu chí chuyển trạng thái rõ ràng.

## Kết luận

Chạy song song hành vi cũ và mới giúp giảm rủi ro khi thay thế hệ thống bằng cách kiểm tra phiên bản mới trên đầu vào tương đương trước khi chuyển quyền xử lý. Thành công phụ thuộc vào việc giữ một nguồn kết quả chính, chặn side effect kép, chuẩn hóa cách so sánh, kiểm soát tải và bảo vệ dữ liệu. Nhóm cần định nghĩa tiêu chí chấp nhận, quan sát diff theo mức độ quan trọng, chuẩn bị cutover/rollback và đặt thời điểm kết thúc giai đoạn chuyển tiếp. Khi có đủ bằng chứng về tính đúng đắn, hiệu năng và khả năng phục hồi, việc chuyển sang phiên bản mới mới có cơ sở vận hành đáng tin cậy.
