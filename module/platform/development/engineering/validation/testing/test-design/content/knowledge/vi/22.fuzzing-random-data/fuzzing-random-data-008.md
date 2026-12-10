# Thu nhỏ, phân loại và lưu đầu vào gây lỗi

## Mục tiêu và phạm vi

Fuzzing tạo ra nhiều đầu vào khác nhau để khám phá lỗi mà bộ test cố định có thể bỏ sót. Khi một đầu vào làm hệ thống crash, treo, vi phạm assertion hoặc trả kết quả sai, nhóm cần giữ lại bằng chứng đủ để tái hiện và điều tra. Đầu vào ban đầu thường rất lớn hoặc phức tạp: một cấu trúc JSON lồng sâu, một chuỗi byte dài, một tệp có hàng nghìn bản ghi hoặc một chuỗi thao tác stateful gồm nhiều bước. Nếu chỉ lưu thông báo lỗi mà không lưu đầu vào và môi trường chạy, lỗi có thể không tái hiện được. Nếu lưu nguyên đầu vào mà không thu nhỏ, việc đọc, phân tích và tạo regression test sẽ tốn nhiều công sức.

Thu nhỏ đầu vào gây lỗi (test case minimization hoặc shrinking) tìm một đầu vào nhỏ hơn nhưng vẫn làm tái hiện cùng lỗi hoặc cùng điều kiện thất bại. Phân loại lỗi (failure classification) xác định hiện tượng quan sát được thuộc nhóm nào và có khả năng xuất phát từ sản phẩm, test harness, công cụ fuzzing hay môi trường. Lưu đầu vào (failure preservation) bảo đảm dữ liệu gốc, dữ liệu tối giản, metadata và cách tái hiện được giữ lại để điều tra, chia sẻ và kiểm thử hồi quy.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, bài học tập trung vào quy trình xử lý sau khi fuzzing tìm được một trường hợp đáng chú ý: giữ bản gốc trước khi thay đổi, xác nhận lỗi ổn định, thu nhỏ theo cách có kiểm soát, phân loại theo bằng chứng, loại trùng hợp lý và đưa trường hợp có giá trị vào corpus. Một đầu vào chỉ được xem là phản ví dụ đã xác nhận khi nhóm có thể tái hiện hành vi và phân biệt nó với lỗi môi trường hoặc lỗi của chính harness. Việc thu nhỏ phải bảo toàn điều kiện lỗi cần điều tra; một đầu vào nhỏ hơn nhưng kích hoạt lỗi khác không phải là bản thu nhỏ tương đương.

Sau bài học, người học có thể:

- Giải thích vì sao cần giữ nguyên đầu vào fuzz trước khi thu nhỏ.
- Phân biệt crash, hang, timeout, assertion failure, semantic failure và lỗi harness.
- Xác định một failure predicate đủ rõ để hướng dẫn quá trình shrinking.
- Thu nhỏ đầu vào dạng byte, văn bản, cấu trúc có grammar và chuỗi thao tác.
- Áp dụng delta debugging, hierarchical reduction và grammar-aware shrinking.
- Phân biệt lỗi được tái hiện ổn định với lỗi flaky.
- Giữ nguyên loại lỗi, stack trace hoặc thuộc tính thất bại trong quá trình thu nhỏ.
- Phát hiện khi shrinker làm thay đổi điều kiện kích hoạt hoặc tạo lỗi khác.
- Phân loại và nhóm các lỗi theo signature, nguyên nhân và mức độ ảnh hưởng.
- Lưu raw input, minimized input, seed, phiên bản, cấu hình và bằng chứng.
- Quản lý corpus, deduplication và regression test.
- Bảo vệ dữ liệu nhạy cảm trong đầu vào và artifact.
- Thiết kế quy trình triage có truy vết từ failure đến test case và requirement.

## 1. Vì sao phải thu nhỏ và lưu đầu vào gây lỗi?

Một fuzz run có thể tạo ra đầu vào hàng megabyte hoặc chuỗi thao tác dài. Thông báo lỗi thường chỉ cho biết nơi chương trình dừng, không giải thích dữ liệu tối thiểu nào kích hoạt lỗi. Thu nhỏ giúp biến một hiện tượng khó đọc thành ví dụ có thể hiểu và tái hiện.

Ví dụ một parser xử lý tệp CSV có 20.000 dòng bị crash. Đầu vào ban đầu có thể chứa:

- Nhiều dòng hợp lệ không liên quan.
- Một số trường tùy chọn.
- Dấu phân cách và ký tự escape.
- Một dòng dữ liệu bất thường.
- Header phức tạp.
- Một chuỗi byte lỗi mã hóa.

Sau khi thu nhỏ, nhóm có thể tìm ra chỉ cần header có một cột và một dòng chứa dấu quote chưa đóng là đủ làm parser truy cập bộ nhớ sai. Ví dụ tối giản giúp developer hiểu nguyên nhân nhanh hơn và tạo regression test chính xác hơn.

### 1.1. Lợi ích của minimization

- **Dễ hiểu:** loại bỏ dữ liệu không cần thiết để thấy cấu trúc gây lỗi.
- **Tái hiện nhanh:** đầu vào nhỏ thường chạy nhanh hơn và ít phụ thuộc môi trường.
- **Debug hiệu quả:** giảm số nhánh và trạng thái cần theo dõi.
- **Regression rõ ràng:** test nhỏ dễ review, bảo trì và chạy trong CI.
- **Phân loại chính xác:** giúp phân biệt nhiều lỗi cùng xuất hiện trong một đầu vào lớn.
- **Chia sẻ an toàn hơn:** có thể loại dữ liệu nhạy cảm không liên quan sau khi giữ bản gốc theo chính sách.

### 1.2. Vì sao không được bỏ bản gốc?

Bản tối giản có thể không giữ hết ngữ cảnh ban đầu. Trong khi đó, raw input là bằng chứng chính xác về điều fuzzing đã tạo ra. Nếu chỉ lưu bản đã shrink:

- Không thể kiểm tra lại quá trình shrink.
- Có thể mất dấu một lỗi thứ hai trong cùng đầu vào.
- Không thể tái tạo kết quả fuzz run ban đầu.
- Khó xác minh seed hoặc generator có tạo đúng dữ liệu.
- Có thể bỏ sót byte đặc biệt hoặc metadata của file gốc.

Do đó, lưu raw input trước, sau đó tạo bản tối giản thành artifact riêng. Không ghi đè raw input.

### 1.3. Ba artifact cần phân biệt

| Artifact | Nội dung | Mục đích |
|---|---|---|
| Raw failure input | Đầu vào chính xác do fuzzing tạo ra | Bằng chứng ban đầu và khả năng tái tạo |
| Minimized input | Đầu vào đã thu nhỏ nhưng giữ failure predicate | Debug, review và regression |
| Regression fixture | Bản đầu vào được quản lý để chạy lâu dài | Ngăn lỗi tái xuất hiện |

Ba artifact có thể giống nhau nếu đầu vào ban đầu đã nhỏ. Nhưng chúng có vai trò và vòng đời khác nhau, vì vậy cần định danh và liên kết rõ.

## 2. Xác nhận lỗi trước khi thu nhỏ

Không nên chạy shrinker ngay khi thấy một test thất bại. Trước tiên phải xác định hiện tượng có thật, có thể tái hiện và có liên quan đến đầu vào hay không.

### 2.1. Phân biệt failure với kết quả dự kiến

Một đầu vào không hợp lệ có thể khiến API trả HTTP 400 theo đúng hợp đồng. Đó là kết quả kiểm thử âm thành công, không phải crash. Một parser có thể từ chối file sai định dạng bằng thông báo lỗi có kiểm soát; đó cũng không phải failure nếu yêu cầu quy định như vậy.

Cần xác định oracle:

- Có crash ngoài dự kiến không?
- Có process exit bất thường không?
- Có timeout vượt SLA không?
- Có assertion hoặc invariant bị vi phạm không?
- Có dữ liệu bị sai hoặc mất không?
- Có side effect không mong muốn không?
- Có phản hồi sai so với requirement không?

Không coi mọi non-zero exit code hoặc mọi exception là lỗi sản phẩm.

### 2.2. Tái chạy đầu vào gốc

Trước khi shrink:

1. Sao chép raw input sang khu vực lưu trữ bất biến.
2. Lưu command hoặc test harness dùng để chạy.
3. Lưu seed, phiên bản build và cấu hình.
4. Chạy lại cùng đầu vào trong điều kiện tương đương.
5. Ghi kết quả, thời gian, exit code, stack trace và log.
6. Xác định lỗi có tái hiện ổn định không.

Nếu lỗi không tái hiện, đánh dấu flaky hoặc chưa xác định. Không tuyên bố đầu vào đã được xác nhận chỉ vì một lần chạy có lỗi.

### 2.3. Số lần chạy xác nhận

Số lần lặp phụ thuộc mức độ ổn định và chi phí. Có thể chạy một số lần cố định, ví dụ 5 đến 10 lần cho lỗi có tính ngẫu nhiên, nhưng đây chỉ là cấu hình tham khảo. Với race condition, cần kiểm tra nhiều lịch thực thi hoặc tăng xác suất kích hoạt bằng instrumentation phù hợp.

Ghi lại:

- Số lần chạy.
- Số lần failure.
- Tỷ lệ tái hiện.
- Thời gian đến failure.
- Seed hoặc lịch sự kiện.
- Môi trường và tải.
- Có cần sanitizer hoặc debug build không.

Một failure xuất hiện 2/10 lần cần được phân loại khác với failure xuất hiện 10/10 lần. Không dùng một ngưỡng chung để kết luận mọi loại lỗi.

### 2.4. Xác định trạng thái đầu vào và môi trường

Một số lỗi phụ thuộc vào trạng thái ngoài đầu vào:

- Database hoặc cache có dữ liệu từ lần chạy trước.
- Biến môi trường.
- Cấu hình feature flag.
- Locale và timezone.
- Thứ tự file hoặc thư mục.
- Tải CPU, bộ nhớ hoặc lịch thread.
- Phiên bản dependency.
- Dịch vụ ngoài.
- Quyền truy cập và user identity.

Nếu không cố định hoặc ghi lại các yếu tố này, shrinker có thể cho kết quả không nhất quán. Một đầu vào có thể gây lỗi trong môi trường A nhưng không gây lỗi trong môi trường B.

## 3. Phân loại hiện tượng thất bại

Phân loại giúp chọn cách thu nhỏ và ưu tiên xử lý phù hợp. Nên phân biệt hiện tượng quan sát được với nguyên nhân gốc: một crash là triệu chứng, còn nguyên nhân có thể là out-of-bounds, use-after-free, null dereference hoặc lỗi dữ liệu.

### 3.1. Crash

Crash là process hoặc thành phần bị dừng bất thường:

- Segmentation fault hoặc access violation.
- Abort do assertion nội bộ.
- Unhandled exception.
- Runtime panic.
- Process bị hệ điều hành kết thúc.

Bằng chứng nên gồm exit code, signal hoặc exception type, stack trace, sanitizer report và raw input.

Không gộp mọi crash thành một nhóm duy nhất. Hai crash có cùng exit code có thể có nguyên nhân khác nhau; ngược lại, cùng một lỗi bộ nhớ có thể biểu hiện bằng nhiều stack trace tùy build.

### 3.2. Hang và timeout

Hang là hệ thống không tiến triển trong điều kiện đã xác định. Timeout là giới hạn quan sát bị vượt qua.

Có thể do:

- Vòng lặp vô hạn.
- Deadlock.
- Chờ lock.
- Retry không giới hạn.
- Đệ quy quá sâu.
- Thuật toán có độ phức tạp tăng đột biến.
- Chờ I/O hoặc dependency không phản hồi.

Cần phân biệt timeout của test runner với timeout do sản phẩm quy định. Shrinking hang khó hơn crash vì mỗi lần thử có thể tốn thời gian; cần timeout có kiểm soát và lưu stack hoặc thread dump nếu có.

### 3.3. Assertion hoặc invariant failure

Đây là trường hợp một điều kiện được kỳ vọng đúng nhưng bị vi phạm:

- Số dư âm.
- Tổng debit và credit không cân bằng.
- Số lượng phần tử sau xử lý bị sai.
- Trạng thái không hợp lệ.
- Một đối tượng xuất hiện hai lần.
- Invariant của model bị phá vỡ.

Assertion failure có thể đến từ assertion trong code sản phẩm, test assertion hoặc oracle của harness. Phải ghi rõ nguồn assertion để không nhầm lỗi test với lỗi sản phẩm.

### 3.4. Semantic failure

Semantic failure là hệ thống vẫn chạy bình thường nhưng trả kết quả sai:

- Parse thành công nhưng mất trường.
- Tính tổng sai.
- Trả sai quyền.
- Bỏ sót bản ghi.
- Chuyển trạng thái sai.
- Ghi dữ liệu không đúng.
- Phản hồi không khớp requirement.

Đây là nhóm dễ bị bỏ qua nếu fuzz harness chỉ xem crash là failure. Cần có oracle, invariant hoặc metamorphic relation để phát hiện.

### 3.5. Resource exhaustion

Một đầu vào có thể làm tiêu thụ tài nguyên vượt mức:

- Memory exhaustion.
- CPU spike.
- Stack overflow.
- File descriptor leak.
- Disk exhaustion.
- Queue tăng không kiểm soát.
- Allocation quá lớn.

Không phải mọi mức dùng tài nguyên cao đều là lỗi. Cần đối chiếu với giới hạn, SLA, kích thước đầu vào và môi trường. Lưu peak memory, CPU time, wall-clock time và resource limit.

### 3.6. Lỗi harness, generator hoặc môi trường

Ví dụ:

- Generator tạo cấu trúc sai với schema mà harness yêu cầu.
- Harness giải mã output sai.
- Test timeout quá thấp.
- Fixture không tồn tại.
- Dependency bị mất kết nối.
- Container hoặc máy chạy hết dung lượng.
- Sanitizer runtime lỗi.
- Công cụ fuzzing bị cấu hình sai.

Các trường hợp này cần được ghi nhận nhưng không tự động mở defect cho sản phẩm. Nếu không phân loại, corpus có thể bị lấp đầy bởi đầu vào gây lỗi harness.

### 3.7. Bảng phân loại ban đầu

| Failure class | Dấu hiệu | Bằng chứng cần giữ |
|---|---|---|
| Crash | Process dừng bất thường | Exit code, signal, stack, raw input |
| Hang | Không tiến triển | Timeout, thread dump, trace |
| Assertion | Điều kiện bị vi phạm | Assertion ID, actual/expected |
| Semantic | Output hoặc state sai | Input, output, oracle, state diff |
| Resource | Vượt giới hạn tài nguyên | CPU, memory, time, limit |
| Harness | Runner hoặc generator lỗi | Harness log, config, version |
| Environment | Dependency hoặc môi trường lỗi | Environment snapshot, service logs |
| Flaky | Không tái hiện ổn định | Tỷ lệ tái hiện, seed, lịch chạy |

## 4. Failure predicate: điều kiện phải được giữ trong lúc shrink

Shrinker cần biết một candidate nhỏ hơn có còn tái hiện lỗi hay không. Điều kiện này gọi là failure predicate hoặc interestingness test.

### 4.1. Predicate quá rộng

Giả sử đầu vào ban đầu gây use-after-free. Nếu predicate chỉ kiểm tra process có crash, shrinker có thể tìm được đầu vào nhỏ hơn gây null dereference. Đầu vào mới vẫn crash nhưng không còn là cùng lỗi cần điều tra.

Đó có thể là một bug khác có giá trị, nhưng không nên thay thế bằng chứng của lỗi ban đầu.

### 4.2. Predicate quá hẹp

Nếu predicate yêu cầu stack trace giống hệt từng dòng, thay đổi địa chỉ bộ nhớ hoặc build symbol có thể làm candidate hợp lệ bị loại. Predicate quá hẹp khiến shrinker không tìm được bản nhỏ hơn dù lỗi vẫn còn.

Cần chọn tín hiệu ổn định:

- Crash class hoặc sanitizer category.
- Function hoặc module liên quan.
- Assertion ID.
- Error code cụ thể.
- Thuộc tính sai đã quan sát.
- Một tập điều kiện kết hợp.

### 4.3. Predicate theo nhiều mức

Có thể xác định ba mức:

1. **Predicate tái hiện:** xác nhận hiện tượng thất bại chính có xảy ra.
2. **Predicate cùng lớp lỗi:** xác nhận loại lỗi vẫn tương ứng với failure ban đầu.
3. **Predicate cùng nguyên nhân hoặc vị trí:** xác nhận lỗi vẫn nằm ở vùng code hoặc điều kiện cụ thể.

Trong giai đoạn đầu, dùng predicate tái hiện và cùng lớp lỗi. Khi đã xác định nguyên nhân, có thể thêm tín hiệu cụ thể hơn. Lưu cả raw result để reviewer hiểu tiêu chí shrink.

### 4.4. Ví dụ predicate cho crash

~~~text
interesting(input):
    result = run_target(input, timeout=2 seconds)
    return (
        result.exit_kind == CRASH
        AND result.sanitizer == "heap-buffer-overflow"
        AND result.stack_contains("parse_record")
    )
~~~

Ví dụ chỉ minh họa. Trong thực tế, stack function có thể bị inline hoặc đổi tên giữa các build; cần chọn signature phù hợp với công cụ và phiên bản.

### 4.5. Predicate cho semantic failure

~~~text
interesting(input):
    actual = run_target(input)
    expected = reference_model(input)
    return actual.status == "SUCCESS"
        AND actual.total != expected.total
~~~

Oracle phải độc lập và có căn cứ. Nếu reference model dùng cùng implementation hoặc cùng lỗi công thức, predicate có thể không phát hiện đúng failure.

### 4.6. Predicate cho hang

~~~text
interesting(input):
    result = run_target(input, timeout=5 seconds)
    return result.timed_out
        AND result.target_process_alive
~~~

Cần phân biệt process bị treo với runner không nhận được output do pipe hoặc harness. Có thể cần thread dump hoặc heartbeat để xác nhận.

## 5. Các kỹ thuật thu nhỏ đầu vào

Chọn kỹ thuật theo dạng dữ liệu. Không phải mọi đầu vào đều có thể thu nhỏ bằng cách xóa byte ngẫu nhiên.

### 5.1. Byte-level reduction

Với input dạng byte, thử:

- Xóa một đoạn byte.
- Xóa một byte.
- Thay byte bằng 0.
- Thay byte bằng giá trị lặp.
- Giảm độ dài buffer.
- Giảm số lượng khối.
- Rút ngắn phần payload.

Cách này phù hợp với parser nhị phân hoặc giao thức có cấu trúc đơn giản. Với định dạng phức tạp, xóa byte có thể phá cấu trúc và làm failure predicate không còn đúng.

### 5.2. Delta debugging

Delta debugging giảm đầu vào bằng cách chia thành các phần và thử loại bỏ từng phần. Một thuật toán thường gặp là ddmin:

1. Chia đầu vào thành n phần.
2. Thử bỏ từng phần.
3. Nếu bỏ phần nào mà failure vẫn còn, giữ đầu vào đã giảm.
4. Nếu không bỏ được phần nào, tăng số phần chia nhỏ hơn.
5. Lặp lại cho đến khi không còn reduction được theo chiến lược.

Ví dụ, một danh sách 64 thao tác có thể được chia thành các nhóm; thử bỏ từng nửa để tìm tập thao tác nhỏ hơn vẫn gây lỗi.

Delta debugging không nhất thiết tìm được đầu vào nhỏ nhất toàn cục. Kết quả phụ thuộc thứ tự thử, cách phân đoạn và predicate.

### 5.3. Hierarchical reduction

Với dữ liệu có cấu trúc phân cấp như JSON, XML, AST hoặc object graph, giảm từ cấp cao xuống cấp thấp:

- Bỏ trường tùy chọn.
- Bỏ phần tử trong array.
- Bỏ object con.
- Giảm số node.
- Giảm độ sâu lồng nhau.
- Rút ngắn giá trị chuỗi.
- Giảm số hoặc kích thước trường.

Cần duy trì cấu trúc hợp lệ nếu lỗi chỉ xuất hiện trên dữ liệu hợp lệ. Nếu mục tiêu là kiểm tra parser với dữ liệu malformed, không nhất thiết phải giữ schema hợp lệ; phải giữ đúng loại lỗi parser cần tái hiện.

### 5.4. Grammar-aware shrinking

Với đầu vào theo grammar, shrinker hiểu cấu trúc cú pháp:

- Token.
- Expression.
- Statement.
- Node AST.
- Field theo schema.
- Segment của protocol.

Ví dụ một biểu thức:

~~~text
((a + b) * (c - d)) / e
~~~

Có thể thử giảm thành:

~~~text
a / e
~~~

hoặc thay expression con bằng hằng số nếu grammar cho phép. Cách này giữ cú pháp hợp lệ tốt hơn xóa byte tùy ý.

Tuy nhiên, nếu bug nằm ở parser malformed input, grammar-aware shrinker chỉ tạo dữ liệu hợp lệ có thể bỏ mất trường hợp lỗi. Có thể cần hai chiến lược song song: một giữ grammar hợp lệ, một giữ đặc điểm malformed.

### 5.5. Value shrinking

Giảm giá trị dữ liệu:

- Số nguyên tiến về 0 hoặc biên nhỏ.
- Số âm tiến về -1 hoặc 0.
- Chuỗi giảm độ dài.
- Mảng giảm số phần tử.
- Timestamp tiến về mốc đơn giản.
- Độ sâu cấu trúc giảm.
- Enum chuyển về giá trị mặc định nếu vẫn giữ lỗi.

Không giả định giá trị nhỏ hơn luôn đơn giản hơn về ngữ nghĩa. Với overflow, giá trị lớn có thể là điều kiện bắt buộc; shrinker phải giữ ngưỡng gây lỗi.

### 5.6. Sequence shrinking

Với stateful fuzzing, đầu vào là chuỗi thao tác. Có thể:

- Xóa một thao tác.
- Xóa một đoạn liên tiếp.
- Rút ngắn sequence.
- Thay thao tác bằng no-op.
- Giảm tham số của thao tác.
- Đơn giản hóa trạng thái khởi đầu.
- Bỏ các bước setup không cần thiết.

Cần giữ tiền điều kiện của các thao tác còn lại. Nếu xóa bước tạo tài khoản khiến bước chuyển tiền sau đó thất bại vì tài khoản không tồn tại, lỗi mới không còn là lỗi ban đầu.

## 6. Thu nhỏ có bảo toàn ngữ nghĩa

Thu nhỏ đầu vào không chỉ là giảm kích thước byte. Mục tiêu là giữ điều kiện gây lỗi và các ràng buộc cần thiết.

### 6.1. Bảo toàn cấu trúc

Với JSON, có thể yêu cầu candidate sau shrink vẫn parse được. Với XML, giữ cân bằng tag. Với protocol, giữ header và length field nhất quán. Với AST, giữ cây hợp cú pháp.

Nếu lỗi nằm ở parser xử lý malformed input, predicate phải bảo đảm candidate vẫn thuộc lớp malformed liên quan. Không biến một malformed input gây buffer overflow thành một file hợp lệ gây lỗi validation khác.

### 6.2. Bảo toàn quan hệ dữ liệu

Ví dụ đầu vào có:

- total = subtotal - discount.
- start_date <= end_date.
- item_count khớp số phần tử.
- length field bằng độ dài payload.
- ID tham chiếu đến một node trong graph.

Nếu quan hệ này là tiền điều kiện của lỗi, shrinker cần cập nhật các trường phụ thuộc sau mỗi reduction. Nếu lỗi xuất phát từ chính việc length field sai, không được tự động sửa nó thành đúng.

### 6.3. Bảo toàn trạng thái

Với chuỗi thao tác:

- Tạo tài khoản.
- Nạp tiền.
- Khóa tài khoản.
- Rút tiền.
- Mở khóa.

Nếu lỗi xảy ra khi rút tiền sau khi khóa, shrinker phải giữ trạng thái tài khoản LOCKED tại bước rút. Xóa thao tác khóa sẽ làm mất điều kiện kích hoạt.

Có thể dùng model state để kiểm tra candidate còn đạt trạng thái cần thiết trước khi chạy sản phẩm.

### 6.4. Bảo toàn môi trường và cấu hình

Một lỗi có thể chỉ xuất hiện khi:

- Feature flag bật.
- Locale cụ thể.
- Memory limit thấp.
- Thread count lớn.
- Sanitizer bật.
- Một phiên bản dependency cụ thể.
- Một trạng thái database nhất định.

Minimized input phải đi kèm cấu hình đó. Không được thu nhỏ bằng cách thay môi trường theo cách làm lỗi biến mất rồi tuyên bố đã tìm được đầu vào tối giản.

## 7. Quy trình shrinking có kiểm soát

### 7.1. Chuẩn bị

Trước khi chạy shrinker:

- Lưu raw input bất biến.
- Lưu checksum hoặc hash của file.
- Lưu seed và command.
- Lưu target build và cấu hình.
- Xác nhận failure predicate.
- Đặt timeout và resource budget cho mỗi lần thử.
- Chọn shrink strategy theo định dạng.

### 7.2. Thực hiện reduction

Mỗi candidate cần:

1. Tạo từ input hiện tại bằng một phép reduction xác định.
2. Kiểm tra cấu trúc hoặc precondition nếu cần.
3. Chạy target với timeout.
4. Đánh giá failure predicate.
5. Nếu predicate còn đúng, chấp nhận candidate.
6. Nếu predicate không đúng, loại candidate và thử phép reduction khác.
7. Ghi lại số lần thử, thời gian và kết quả.

Không chỉnh tay candidate mà không ghi lại thao tác. Nếu có chỉnh tay sau shrink, lưu thành một artifact mới và ghi rõ khác biệt.

### 7.3. Kết thúc khi nào?

Có thể dừng khi:

- Không tìm được reduction nào giữ predicate.
- Đã đạt giới hạn thời gian hoặc số lần thử.
- Đã đạt kích thước tối thiểu thực tế.
- Candidate đã đủ nhỏ để hiểu và tạo regression.
- Shrinker không còn tiến triển.

Báo rõ trạng thái:

- **1-minimal theo chiến lược:** không thể bỏ một đơn vị reduction riêng lẻ nào mà vẫn giữ predicate.
- **Locally minimal:** không tìm thấy reduction trong tập phép biến đổi đã thử.
- **Budget exhausted:** hết ngân sách trước khi đạt tối thiểu.
- **Not shrinkable:** không có phép reduction phù hợp hoặc cấu trúc không hỗ trợ.

Không gọi một candidate là globally minimal nếu thuật toán không chứng minh được tối ưu toàn cục.

### 7.4. Kiểm tra lại sau khi shrink

Khi có minimized input:

- Chạy lại nhiều lần theo cùng điều kiện xác nhận.
- So sánh failure signature với raw input.
- Kiểm tra cùng failure class.
- Xác minh không có lỗi harness.
- Kiểm tra candidate không phụ thuộc artifact tạm thời.
- Lưu command tái hiện độc lập.

Nếu raw input gây lỗi A nhưng minimized input gây lỗi B, cần giữ cả hai và phân loại riêng.

## 8. Phân loại lỗi theo signature và nguyên nhân

Sau khi có đầu vào nhỏ, phân loại kỹ hơn để tránh nhiều bản ghi trùng hoặc nhóm nhầm lỗi.

### 8.1. Failure signature

Một signature có thể kết hợp:

- Failure class.
- Signal hoặc exception type.
- Sanitizer category.
- Stack frame ổn định.
- Assertion ID.
- Module hoặc function.
- Error code.
- State invariant bị vi phạm.
- Một phần log đã chuẩn hóa.

Ví dụ:

~~~text
ASAN: heap-buffer-overflow
module: csv_parser
function: parse_field
build: parser-v4
~~~

Không nên dùng toàn bộ stack trace có địa chỉ bộ nhớ làm khóa dedup, vì địa chỉ có thể thay đổi giữa các lần chạy.

### 8.2. Phân loại theo triệu chứng và nguyên nhân

Giữ riêng hai trường:

- **Symptom:** điều quan sát được như crash, timeout hoặc sai kết quả.
- **Root cause:** nguyên nhân đã xác nhận như đọc ngoài biên, race condition hoặc sai công thức.

Lúc mới phát hiện, root cause thường là Unknown. Không gán nguyên nhân chỉ dựa trên tên exception.

### 8.3. Deduplication

Có thể gộp các failure nếu có bằng chứng chúng cùng một lỗi:

- Cùng failure signature ổn định.
- Cùng vùng code hoặc assertion.
- Cùng điều kiện kích hoạt.
- Cùng root cause sau điều tra.

Không gộp chỉ vì cùng exit code hoặc cùng test name. Hai input có thể kích hoạt hai bug độc lập nhưng cùng crash process.

### 8.4. Giữ các biến thể có giá trị

Ngay cả khi cùng signature, vẫn có thể cần giữ nhiều input nếu chúng đại diện cho:

- Các đường code khác nhau.
- Các cấu trúc dữ liệu khác nhau.
- Các điều kiện kích hoạt khác nhau.
- Các phiên bản sản phẩm khác nhau.
- Các mức độ ảnh hưởng khác nhau.
- Một biến thể nhỏ nhất và một biến thể gần thực tế.

Dedup không có nghĩa xóa hết bằng chứng. Có thể chọn một regression fixture chính và lưu liên kết đến các biến thể liên quan.

## 9. Lưu trữ đầu vào và metadata tái hiện

Một failure artifact cần đủ thông tin để người khác có thể tái hiện mà không phải đoán.

### 9.1. Nội dung cần lưu

- Raw input.
- Minimized input.
- Hash hoặc checksum.
- Seed của fuzz engine.
- Generator hoặc harness version.
- Target binary hoặc source revision.
- Compiler và build flags.
- Sanitizer hoặc instrumentation.
- OS, architecture và runtime.
- Environment variables có liên quan.
- Command và timeout.
- Số lần chạy, số lần tái hiện.
- Failure signature.
- Stack trace, log hoặc thread dump.
- Shrink strategy và số bước reduction.
- Requirement, model hoặc test ID nếu có.
- Trạng thái triage và người phụ trách.

Không phải metadata nào cũng áp dụng cho mọi dự án. Ghi rõ trường không áp dụng thay vì để người nhận nghĩ rằng đã bị bỏ quên.

### 9.2. Định danh artifact

Có thể dùng ID ổn định:

~~~text
FAIL-2026-0042
RAW-FAIL-2026-0042
MIN-FAIL-2026-0042
REG-FAIL-2026-0042
~~~

Tên file nên tránh nhúng thông tin nhạy cảm hoặc tên người dùng. Hash giúp kiểm tra file có bị thay đổi:

~~~text
sha256: <digest>
~~~

Hash là bằng chứng toàn vẹn, không thay thế nội dung đầu vào hoặc metadata.

### 9.3. Lưu raw và minimized riêng

Ví dụ cấu trúc thư mục:

~~~text
failures/
  FAIL-2026-0042/
    raw-input.bin
    minimized-input.bin
    reproduction.txt
    metadata.json
    stdout.log
    stderr.log
    stacktrace.txt
    shrink-history.json
    README.md
~~~

Đây là ví dụ. Tổ chức cần dùng kho artifact được phê duyệt, phân quyền và chính sách lưu trữ phù hợp. Không tự tạo thư mục trong repository sản phẩm nếu quy trình yêu cầu lưu ở artifact store.

### 9.4. Metadata mẫu

~~~json
{
  "failure_id": "FAIL-2026-0042",
  "classification": "CRASH",
  "status": "CONFIRMED",
  "raw_input": {
    "file": "raw-input.bin",
    "sha256": "..."
  },
  "minimized_input": {
    "file": "minimized-input.bin",
    "sha256": "..."
  },
  "fuzzing": {
    "engine": "example-fuzzer",
    "seed": "0x1234",
    "harness_version": "harness-2.1"
  },
  "target": {
    "revision": "commit-id",
    "build": "debug-asan",
    "platform": "linux-x64"
  },
  "reproduction": {
    "command": "./target minimized-input.bin",
    "timeout_seconds": 5,
    "runs": 10,
    "failures": 10
  },
  "shrink": {
    "strategy": "grammar-aware",
    "attempts": 420,
    "status": "LOCALLY_MINIMAL"
  },
  "signature": "ASAN_HEAP_BUFFER_OVERFLOW_parse_field",
  "requirement_ids": ["REQ-PARSE-04"]
}
~~~

Dữ liệu trên chỉ minh họa. Không ghi token, password, session cookie, thông tin cá nhân hoặc secret vào metadata không được bảo vệ.

## 10. Tái hiện và quản lý lỗi flaky

Một lỗi flaky có thể xuất hiện không đều. Thu nhỏ nó cần chiến lược khác vì mỗi candidate có thể chỉ thất bại với xác suất nhất định.

### 10.1. Tái hiện theo xác suất

Ghi số lần chạy và số lần thất bại. Ví dụ:

- Raw input: 8/10 lần crash.
- Candidate A: 2/10 lần crash.
- Candidate B: 0/10 lần crash.

Candidate A có thể vẫn giữ lỗi với xác suất thấp, nhưng cần nhiều lần chạy hơn để kết luận. Candidate B chưa có bằng chứng giữ predicate.

### 10.2. Predicate cho flaky failure

Có thể định nghĩa:

- Crash ít nhất k lần trong n lần chạy.
- Timeout trong một tỷ lệ xác định.
- Assertion fail với cùng ID.
- Một trạng thái sai xuất hiện sau một chuỗi thao tác.

Ngưỡng k/n phải được chọn theo chi phí và mức tin cậy. Ghi rõ ngưỡng; không thay đổi ngầm trong quá trình shrink.

### 10.3. Kiểm soát nguồn ngẫu nhiên và concurrency

Đối với race hoặc lỗi thời gian:

- Ghi seed và scheduler configuration nếu có.
- Cố định clock khi phù hợp.
- Lưu lịch sự kiện hoặc trace.
- Tăng số lần chạy candidate.
- Dùng instrumentation để ghi thứ tự thao tác.
- Giữ cùng resource limits.
- Tránh chạy nhiều shrink job cạnh tranh nếu chúng ảnh hưởng timing.

Không loại bỏ concurrency chỉ để làm lỗi ổn định nếu concurrency chính là điều kiện gây lỗi.

### 10.4. Phân loại kết quả shrink flaky

- **Confirmed:** tái hiện đủ theo tiêu chí.
- **Probable:** có tái hiện nhưng chưa đạt mức xác nhận.
- **Flaky:** tỷ lệ thay đổi đáng kể hoặc phụ thuộc lịch chạy.
- **Not reproduced:** không tái hiện trong ngân sách xác định.
- **Blocked:** không thể chạy do môi trường hoặc dependency.

Không chuyển Not reproduced thành Infeasible. Nó chỉ có nghĩa chưa tái hiện được trong điều kiện đã thử.

## 11. Ví dụ thực hành: thu nhỏ đầu vào gây lỗi parser

Giả sử fuzzing tìm được một file nhị phân 8 KB làm parser crash với sanitizer report chỉ ra đọc ngoài biên trong hàm parse field.

### 11.1. Giữ bằng chứng gốc

Ghi:

- Raw input và SHA-256.
- Seed.
- Build debug có sanitizer.
- Command chạy.
- Stack trace.
- Failure class: crash.
- Signature: heap-buffer-overflow trong parser.
- Số lần tái hiện.

Raw input không được chỉnh sửa.

### 11.2. Xác định predicate

~~~text
P(input):
    run parser with ASAN
    return:
      process crashes
      AND report category is heap-buffer-overflow
      AND stack contains parse_field
~~~

Predicate này giữ đúng lớp lỗi. Nếu candidate chỉ gây lỗi parse error hoặc segmentation fault ở module khác, không chấp nhận làm bản shrink của failure hiện tại.

### 11.3. Thực hiện reduction

Một trình tự minh họa:

1. Bỏ nửa payload sau.
2. Chạy lại predicate.
3. Nếu lỗi còn, giữ candidate nhỏ hơn.
4. Nếu lỗi mất, hoàn nguyên và thử phần khác.
5. Bỏ các block không cần thiết.
6. Giảm số record.
7. Rút ngắn field.
8. Giảm độ dài byte sequence.
9. Thử đơn giản hóa header.
10. Kiểm tra lại candidate cuối nhiều lần.

Kết quả có thể thu từ 8 KB xuống vài chục byte. Không có con số cố định; độ nhỏ phụ thuộc cấu trúc và predicate.

### 11.4. Phân loại và lưu

| Field | Kết quả minh họa |
|---|---|
| Failure ID | FAIL-2026-0042 |
| Failure class | CRASH |
| Signature | ASAN heap-buffer-overflow / parse_field |
| Raw input | 8 KB |
| Minimized input | 34 bytes |
| Reproduction | 10/10 lần |
| Shrink strategy | Byte + structure-aware |
| Shrink status | Locally minimal |
| Root cause | Pending investigation |
| Regression status | Ready for review |

Không ghi root cause là confirmed nếu developer chưa xác nhận. Bản 34 byte có thể dùng để tạo regression sau khi review.

### 11.5. Khi shrinker tạo lỗi khác

Giả sử candidate 12 byte không còn heap-buffer-overflow mà chỉ tạo parse error. Candidate này không giữ predicate. Có thể lưu như một test validation riêng nếu có giá trị, nhưng không thay thế minimized input 34 byte.

## 12. Tạo regression test từ đầu vào đã thu nhỏ

Minimized input có giá trị lâu dài khi được chuyển thành test có thể chạy lặp.

### 12.1. Tiêu chí đưa vào regression corpus

Một candidate phù hợp khi:

- Tái hiện được lỗi hoặc đại diện rõ cho bug đã xác nhận.
- Có failure signature và metadata.
- Không phụ thuộc dữ liệu hoặc secret ngoài phạm vi.
- Chạy ổn định trong môi trường CI phù hợp.
- Có thời gian chạy chấp nhận được.
- Có liên kết đến defect hoặc requirement.
- Có người review và quyết định lưu.

Không phải mọi input fuzz đều cần vào regression suite chính. Input quá lớn, flaky hoặc phụ thuộc môi trường có thể ở corpus khám phá riêng.

### 12.2. Test regression phải kiểm tra điều gì?

Với crash đã sửa, regression có thể xác minh:

- Parser không crash.
- Trả lỗi có kiểm soát nếu input malformed.
- Không đọc hoặc ghi ngoài biên.
- Không làm hỏng dữ liệu đã xử lý.
- Không phát sinh side effect ngoài ý muốn.

Không chỉ kiểm tra process exit code bằng 0 nếu contract yêu cầu từ chối input malformed. Một phản hồi lỗi hợp lệ có thể là expected result.

### 12.3. Giữ liên kết với defect

Regression fixture nên lưu:

- Failure ID.
- Defect ID.
- Requirement hoặc rule liên quan.
- Raw input reference.
- Minimized input reference.
- Expected behavior sau fix.
- Build hoặc phiên bản đầu tiên có fix.
- Người review.
- Ngày đưa vào corpus.

Điều này giúp biết vì sao fixture tồn tại và khi nào có thể retire.

## 13. Quản lý corpus và deduplication

Corpus là tập đầu vào được giữ lại để fuzzing tiếp tục khám phá. Corpus có thể gồm seed ban đầu, input có coverage mới, input gây lỗi và regression fixtures.

### 13.1. Không phải input nào cũng nên lưu lâu dài

Có thể phân nhóm:

- **Seed corpus:** đầu vào khởi tạo fuzzing.
- **Coverage corpus:** đầu vào giúp mở rộng coverage.
- **Failure corpus:** đầu vào gây lỗi đã được ghi nhận.
- **Regression corpus:** đầu vào kiểm tra lỗi đã sửa.
- **Quarantine corpus:** đầu vào flaky hoặc chưa phân loại.

Mỗi nhóm có chính sách giữ và chạy khác nhau. Không xóa failure artifact chỉ vì nó không tạo thêm coverage.

### 13.2. Dedup theo coverage

Một số fuzzer giữ input mới nếu nó mở rộng coverage hoặc tạo trạng thái mới. Đây là dedup dựa trên tín hiệu coverage, không phải bằng chứng hai input có cùng ngữ nghĩa.

Input không tăng coverage vẫn có thể có giá trị nếu nó:

- Tạo lỗi mới.
- Kích hoạt một assertion khác.
- Đại diện lớp dữ liệu rủi ro.
- Là trường hợp regression.
- Giúp tái hiện lỗi flaky.

### 13.3. Dedup failure

Để nhóm failure, dùng signature ổn định và triage. Giữ raw và minimized input cho mỗi failure ID; nếu nhiều ID cùng root cause, liên kết chúng vào một defect nhưng không xóa dấu vết.

### 13.4. Retention và lifecycle

Quy định:

- Ai được thêm, sửa hoặc xóa corpus.
- Khi nào chuyển quarantine sang confirmed.
- Khi nào regression fixture được đưa vào CI.
- Bao lâu lưu raw artifact.
- Cách xử lý dữ liệu nhạy cảm.
- Cách archive fixture không còn tương thích.
- Cách tái kiểm tra khi target hoặc harness đổi phiên bản.

Không tự xóa artifact theo thời gian nếu chưa có chính sách retention.

## 14. Bảo vệ dữ liệu và tính toàn vẹn của artifact

Fuzz input có thể chứa thông tin cá nhân, token, dữ liệu production hoặc payload nhạy cảm. Việc lưu giữ cần tuân theo chính sách dữ liệu của tổ chức.

### 14.1. Dữ liệu nhạy cảm

Trước khi chia sẻ:

- Xác định có chứa secret hoặc thông tin cá nhân không.
- Giữ bản gốc trong kho có phân quyền phù hợp.
- Tạo bản đã redact nếu cần chia sẻ rộng.
- Ghi rõ bản nào đã thay đổi.
- Kiểm tra việc redact không làm mất điều kiện lỗi.
- Không đưa secret vào tên file, commit message hoặc log công khai.

Nếu cần giữ chính xác byte gây lỗi, lưu bản gốc được bảo vệ và tạo bản sanitized riêng. Không thay thế bản gốc bằng bản đã redact.

### 14.2. Kiểm tra tính toàn vẹn

Dùng hash để xác nhận file không bị thay đổi. Có thể lưu hash cho cả raw và minimized input. Sau khi copy giữa artifact store và môi trường CI, kiểm tra hash trước khi chạy.

### 14.3. Quyền truy cập và audit

Lưu ai đã:

- Tạo artifact.
- Thu nhỏ.
- Chỉnh sửa metadata.
- Chuyển trạng thái triage.
- Thêm vào regression corpus.
- Xóa hoặc archive.

Với lỗi bảo mật, giới hạn người xem và tuân theo quy trình xử lý vulnerability của tổ chức.

## 15. Phân tích lỗi sau khi có minimized input

Đầu vào tối giản giúp điều tra, nhưng không tự xác định nguyên nhân gốc.

### 15.1. Phân tích theo giả thuyết

Dựa vào failure signature, đặt giả thuyết:

- Kích thước length field sai.
- Parser không kiểm tra biên.
- State machine cho phép chuyển trạng thái không hợp lệ.
- Retry không có giới hạn.
- Một biến bị dùng trước khi khởi tạo.
- Race condition giữa hai thao tác.
- Sai quy tắc chuẩn hóa.

Sau đó tạo test hoặc instrumentation để xác nhận. Không sửa sản phẩm chỉ dựa trên phỏng đoán.

### 15.2. So sánh raw và minimized

Có thể so sánh:

- Những trường còn giữ.
- Các byte hoặc node đã loại.
- Cấu trúc tối thiểu còn lại.
- Các điều kiện path hoặc state.
- Side effect trước và sau.
- Stack trace và signature.
- Thời gian đến failure.

Sự khác biệt giúp nhận ra thành phần nào có thể không cần thiết, nhưng không chứng minh mọi thành phần đã loại đều vô nghĩa trong mọi trường hợp.

### 15.3. Khi có nhiều lỗi trong một input

Một input lớn có thể kích hoạt nhiều lỗi. Shrinking theo predicate A có thể loại mất lỗi B. Vì vậy:

- Giữ raw input.
- Ghi từng failure signature.
- Chạy các predicate độc lập nếu cần.
- Tạo minimized input riêng cho từng lỗi.
- Liên kết tất cả với cùng raw failure ID.

Không ép một minimized input duy nhất đại diện cho mọi lỗi.

## 16. Quy trình thực hành từ fuzz failure đến regression

1. **Phát hiện:** ghi nhận failure event và ID duy nhất.
2. **Bảo toàn:** lưu raw input, hash, seed và log trước mọi thay đổi.
3. **Xác định môi trường:** lưu target build, harness, cấu hình và dependency.
4. **Xác nhận:** chạy lại raw input theo điều kiện tái hiện.
5. **Phân loại sơ bộ:** crash, hang, assertion, semantic, resource, harness hoặc environment.
6. **Định nghĩa predicate:** mô tả tín hiệu cần giữ trong lúc shrink.
7. **Chọn shrinker:** byte-level, delta debugging, hierarchical, grammar-aware, value hoặc sequence.
8. **Thu nhỏ:** thử candidate theo ngân sách và ghi lịch sử reduction.
9. **Xác nhận minimized input:** chạy lại nhiều lần và so sánh signature.
10. **Phân loại chi tiết:** symptom, root cause nếu đã xác nhận, mức độ ảnh hưởng và trạng thái.
11. **Dedup:** tìm failure tương đương theo signature và triage.
12. **Tạo regression:** chuyển input tối giản thành fixture có expected behavior.
13. **Lưu trữ:** giữ raw, minimized, metadata và liên kết defect.
14. **Review bảo mật:** kiểm tra secret và dữ liệu cá nhân.
15. **Cập nhật corpus:** đưa vào nhóm phù hợp và cấu hình CI.
16. **Theo dõi:** đánh giá lại khi target, harness, dependency hoặc policy thay đổi.

## 17. Mẫu biểu dùng trong thực tế

### 17.1. Mẫu failure record

| Field | Nội dung |
|---|---|
| Failure ID | FAIL-YYYY-NNNN |
| Detected at | Thời điểm phát hiện |
| Target | Module hoặc binary |
| Failure class | Crash / Hang / Assertion / Semantic / Resource / Harness |
| Symptom | Hiện tượng quan sát |
| Raw input reference | Artifact ID hoặc đường dẫn |
| Input hash | SHA-256 |
| Seed | Fuzz seed |
| Reproduction rate | Số lần fail / tổng lần chạy |
| Environment | OS, runtime, build, config |
| Signature | Stack, assertion hoặc semantic signature |
| Status | New / Confirming / Confirmed / Flaky / Blocked |

### 17.2. Mẫu shrink record

| Field | Nội dung |
|---|---|
| Shrink ID | SHRINK-001 |
| Failure ID | FAIL-2026-0042 |
| Predicate | Điều kiện xác nhận failure |
| Strategy | Byte / Delta / Grammar / Sequence |
| Raw size | Kích thước ban đầu |
| Minimized size | Kích thước sau shrink |
| Attempts | Số candidate đã thử |
| Duration | Thời gian |
| Failure signature preserved | Yes / No |
| Minimality status | 1-minimal / Local / Budget exhausted |
| Seed / Environment | Thông tin tái hiện |
| Reviewer | Người review |

### 17.3. Mẫu reproduction record

| Field | Nội dung |
|---|---|
| Reproduction ID | REPRO-001 |
| Failure ID | FAIL-2026-0042 |
| Command | Lệnh tái hiện |
| Working directory | Thư mục chạy |
| Input artifact | Raw hoặc minimized |
| Target revision | Commit hoặc version |
| Build flags | Debug, sanitizer, optimization |
| Timeout | Giới hạn chạy |
| Runs | Tổng lần chạy |
| Failures | Số lần tái hiện |
| Output evidence | Log, stack, trace |
| Result | Confirmed / Flaky / Not reproduced |

### 17.4. Mẫu failure triage

| Field | Nội dung |
|---|---|
| Failure ID | FAIL-2026-0042 |
| Symptom | Crash |
| Suspected component | Parser |
| Root cause | Unknown / Confirmed cause |
| Severity | Theo thang dự án |
| Product defect? | Yes / No / Pending |
| Harness issue? | Yes / No / Pending |
| Related failures | Các Failure ID liên quan |
| Defect ID | Ticket được liên kết |
| Owner | Người chịu trách nhiệm |
| Decision | Fix / Duplicate / Invalid / Defer |
| Evidence | Artifact và log |

### 17.5. Mẫu regression fixture

| Field | Nội dung |
|---|---|
| Regression ID | REG-001 |
| Failure ID | FAIL-2026-0042 |
| Defect ID | BUG-001 |
| Fixture | Đường dẫn minimized input |
| Expected behavior | Không crash; từ chối hoặc xử lý theo contract |
| Requirement ID | REQ-PARSE-04 |
| Target version | Phiên bản có fix |
| CI group | Smoke / Regression / Fuzz seed |
| Retention | Theo chính sách |
| Review status | Approved / Pending |

## 18. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Thu nhỏ trước khi lưu raw input | Mất bằng chứng gốc | Lưu bản gốc và hash trước |
| Predicate chỉ kiểm tra có crash | Shrinker chuyển sang bug khác | Giữ failure class hoặc signature |
| Predicate quá phụ thuộc stack chính xác | Không thu nhỏ được lỗi còn tồn tại | Dùng tín hiệu ổn định phù hợp |
| Chỉ chạy một lần để xác nhận | Nhầm flaky hoặc lỗi môi trường | Tái chạy và ghi tỷ lệ |
| Xóa thao tác setup trong stateful input | Candidate không còn cùng điều kiện | Bảo toàn state precondition |
| Xóa byte tùy ý trong dữ liệu có cấu trúc | Chỉ tạo lỗi parse khác | Dùng hierarchical hoặc grammar-aware shrink |
| Gọi candidate là tối thiểu toàn cục | Tuyên bố vượt quá bằng chứng | Ghi 1-minimal, local hoặc budget exhausted |
| Gộp mọi crash cùng exit code | Mất các bug độc lập | Dedup theo signature và triage |
| Chỉ lưu minimized input | Không còn raw evidence | Lưu raw và minimized riêng |
| Không lưu seed và build | Không tái hiện được | Lưu metadata đầy đủ |
| Lưu semantic failure mà không có oracle | Không biết output nào sai | Gắn requirement hoặc oracle độc lập |
| Đưa mọi failure vào CI | CI chậm và flaky | Chọn regression fixture ổn định |
| Xóa input không tăng coverage | Mất regression hoặc lớp rủi ro | Quản lý corpus theo nhiều mục tiêu |
| Chia sẻ raw input có secret | Rò rỉ dữ liệu | Phân quyền, redact bản chia sẻ và giữ bản gốc bảo vệ |

## 19. Checklist trước khi bàn giao

- [ ] Raw input được lưu trước khi thu nhỏ.
- [ ] Hash hoặc checksum của raw input được ghi.
- [ ] Seed, command, target version và môi trường được lưu.
- [ ] Failure được tái chạy và có tỷ lệ tái hiện.
- [ ] Phân biệt failure sản phẩm với expected rejection.
- [ ] Failure class được xác định.
- [ ] Symptom và root cause được lưu riêng.
- [ ] Failure predicate được định nghĩa đủ rõ.
- [ ] Predicate giữ cùng lớp lỗi hoặc thuộc tính cần điều tra.
- [ ] Shrink strategy phù hợp định dạng đầu vào.
- [ ] Candidate được kiểm tra cấu trúc và trạng thái khi cần.
- [ ] Timeout và ngân sách shrink được ghi.
- [ ] Minimized input được xác nhận lại nhiều lần.
- [ ] Raw và minimized input được lưu thành artifact riêng.
- [ ] Minimality status được mô tả đúng mức bằng chứng.
- [ ] Các lỗi khác trong raw input được xem xét độc lập.
- [ ] Failure signature được chuẩn hóa để hỗ trợ dedup.
- [ ] Không gộp lỗi chỉ dựa trên exit code.
- [ ] Metadata đủ để tái hiện ở môi trường khác.
- [ ] Dữ liệu nhạy cảm được bảo vệ và phân quyền.
- [ ] Regression fixture có expected behavior và Requirement ID.
- [ ] Corpus được phân nhóm và có chính sách retention.
- [ ] Tất cả quyết định triage có người phụ trách và bằng chứng.

## Kết luận

Thu nhỏ, phân loại và lưu đầu vào gây lỗi là các bước nối fuzzing với hoạt động sửa lỗi và kiểm thử hồi quy. Raw input phải được bảo toàn trước khi thay đổi. Shrinker cần một failure predicate đủ chính xác để giữ lại cùng hiện tượng hoặc lớp lỗi; một candidate chỉ còn gây một crash khác không phải là bản thu nhỏ tương đương. Phân loại cần tách triệu chứng khỏi nguyên nhân và phân biệt lỗi sản phẩm với harness hoặc môi trường.

Một failure artifact hữu ích gồm raw input, minimized input, seed, phiên bản, cấu hình, command, log, signature và trạng thái triage. Khi đã xác nhận, đầu vào tối giản có thể trở thành regression fixture có expected behavior và truy vết đến requirement hoặc defect. Quản lý corpus cần giữ cả giá trị khám phá lẫn bằng chứng hồi quy, đồng thời bảo vệ dữ liệu nhạy cảm và khả năng tái hiện.

