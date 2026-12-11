# Nhóm nguyên nhân từ thời gian, thứ tự, đồng thời và môi trường

Flaky test là test cho kết quả khác nhau giữa các lần chạy dù mã nguồn, dữ liệu đầu vào và điều kiện được cho là tương đương. Có lần test pass, có lần fail; đôi khi lỗi biến mất khi chạy riêng hoặc xuất hiện khi CI tải cao. Hiện tượng này làm giảm độ tin cậy của pipeline: nhóm không biết một lần đỏ là regression thật, lỗi trong test hay biến động của môi trường.

Phần lớn flaky test có thể được điều tra theo bốn nhóm nguyên nhân: thời gian, thứ tự thực thi, đồng thời và môi trường. Các nhóm có thể chồng lấp. Một thao tác chờ quá ngắn có thể chỉ thất bại khi nhiều worker cùng tải backend; một test phụ thuộc dữ liệu cũ có thể chỉ lộ ra khi thứ tự thay đổi; một browser chậm hơn trong CI có thể làm race condition dễ xuất hiện. Phân loại giúp đặt giả thuyết và chọn phép thử phù hợp, nhưng cần bằng chứng để xác nhận nguyên nhân.

## 1. Nhận diện flaky test và phân biệt với regression ổn định

Một test được xem là flaky khi cùng một điều kiện thực thi có thể cho kết quả không nhất quán. Tuy nhiên, cần kiểm tra xem điều kiện có thật sự giống nhau hay không. Khác commit, browser version, dữ liệu, seed, worker count hoặc môi trường có thể giải thích khác biệt mà không phải flaky theo nghĩa hẹp.

Các dấu hiệu thường gặp:

- Test fail một lần rồi pass khi chạy lại mà không có thay đổi mã nguồn.
- Test chỉ fail trên CI, còn máy phát triển luôn pass.
- Test chỉ fail khi chạy cả suite, khi đảo thứ tự hoặc khi bật nhiều worker.
- Test timeout không ổn định dù thao tác và dữ liệu giống nhau.
- Test phụ thuộc thời điểm trong ngày, thời gian chờ, tải hệ thống hoặc trạng thái dịch vụ ngoài.
- Retry làm pipeline xanh nhưng lần thất bại đầu không có nguyên nhân rõ ràng.

Phân biệt ba tình huống:

| Tình huống | Đặc điểm | Hướng xử lý |
|---|---|---|
| Regression ổn định | Cùng điều kiện tái hiện lỗi gần như mọi lần | Xử lý như defect sản phẩm hoặc test assertion sai |
| Flaky test | Cùng điều kiện tương đương nhưng kết quả thay đổi | Tìm nguồn biến thiên và loại bỏ dependency không kiểm soát |
| Điều kiện chạy thay đổi | Build, dữ liệu, browser, cấu hình hoặc tải khác nhau | Chuẩn hóa và ghi nhận điều kiện trước khi so sánh |

Không nên gọi mọi lỗi chỉ xuất hiện trên CI là flaky. Nếu CI mô phỏng đúng tải hoặc cấu hình thực tế và sản phẩm thường xuyên timeout, đó có thể là defect hiệu năng hoặc độ tin cậy cần xử lý.

## 2. Nhóm nguyên nhân từ thời gian

Nhóm này xuất hiện khi test giả định một hành động sẽ hoàn tất trong một khoảng thời gian cố định, hoặc khi kết quả phụ thuộc đồng hồ, lịch chạy hay thời điểm một tác vụ bất đồng bộ cập nhật trạng thái.

### 2.1. Chờ cố định thay vì chờ điều kiện

Một test dùng `sleep(1000)` sau khi nhấn nút với giả định giao diện sẽ cập nhật trong một giây. Trên máy nhanh, test pass; trên CI bận hoặc mạng chậm, cập nhật chưa xong nên assertion fail. Tăng sleep lên 5 giây có thể làm giảm xác suất lỗi nhưng kéo dài suite và vẫn không bảo đảm.

Ví dụ chưa ổn định:

```ts
await page.getByRole('button', { name: 'Lưu' }).click();
await page.waitForTimeout(1000);
await expect(page.getByRole('status')).toHaveText('Đã lưu');
```

Nên chờ điều kiện có ý nghĩa:

```ts
await page.getByRole('button', { name: 'Lưu' }).click();
await expect(page.getByRole('status')).toHaveText('Đã lưu', {
  timeout: 8000,
});
```

Chờ theo điều kiện cho phép test tiếp tục ngay khi trạng thái đạt và báo lỗi cụ thể nếu không đạt trong giới hạn. Timeout vẫn cần được chọn theo số liệu thực tế; không tăng vô hạn để che request bị treo.

### 2.2. Bất đồng bộ và eventual consistency

Một thao tác có thể hoàn tất ở frontend trước khi dữ liệu được ghi hoặc đồng bộ ở backend. Ví dụ, giao diện hiển thị “Đã gửi” khi message đã vào queue, nhưng consumer cần thêm thời gian để cập nhật database. Test đọc database ngay lập tức có thể thấy dữ liệu cũ.

Hãy xác định chính xác điều kiện hoàn tất theo hợp đồng của hệ thống:

- Request đã được gửi hay response thành công đã nhận?
- Message đã được nhận vào queue hay đã được consumer xử lý?
- Transaction đã commit hay dữ liệu đã được đọc thấy từ replica?
- UI đã cập nhật optimistic state hay server đã xác nhận trạng thái cuối?

Test nên chờ trạng thái cuối có thể quan sát được, dùng polling có giới hạn hoặc chờ event/acknowledgement phù hợp. Không dùng một khoảng sleep tùy ý thay cho đồng bộ.

### 2.3. Đồng hồ, ngày tháng và múi giờ

Test phụ thuộc `Date.now()`, ngày hiện tại, timezone hoặc daylight saving time (DST) có thể thay đổi theo thời điểm chạy. Các lỗi thường gặp gồm token hết hạn giữa lúc test, ngày chuyển tháng, thời điểm nửa đêm, định dạng ngày khác locale hoặc phép tính thời hạn bị lệch do DST.

Biện pháp:

- Tiêm clock hoặc dùng fake timer cho logic thời gian cần kiểm soát.
- Cố định timezone/locale khi test cần kết quả xác định.
- Tạo dữ liệu với timestamp rõ ràng thay vì phụ thuộc ngày hiện tại.
- Dùng UTC cho lưu trữ và so sánh thời điểm; kiểm tra chuyển đổi vùng ở test riêng.
- Bao phủ các ranh giới như cuối ngày, cuối tháng, năm nhuận và chuyển DST.
- Phân biệt wall-clock để ghi timestamp với monotonic clock để đo duration.

Không nên fake toàn bộ thời gian trong test cần xác minh tích hợp thật với scheduler hoặc hệ thống hết hạn. Với loại test đó, dùng clock điều khiển ở service nếu có thể, hoặc tạo kịch bản thời gian có giới hạn và được quản lý riêng.

### 2.4. Animation, debounce, polling và timeout

UI có animation, debounce hoặc throttle có thể làm phần tử xuất hiện muộn, trạng thái chuyển tiếp hoặc event bị trì hoãn. Một test click ngay khi phần tử bắt đầu hiển thị có thể chạy trước khi phần tử ổn định. Một test kiểm tra kết quả tìm kiếm ngay sau khi nhập có thể đọc kết quả của truy vấn trước.

Hãy chờ trạng thái cuối hoặc tín hiệu hoàn tất, ví dụ locator visible/enabled, response của request cụ thể, URL mới hoặc nội dung kết quả khớp truy vấn hiện tại. Nếu animation không thuộc phạm vi kiểm thử, có thể tắt reduced motion trong cấu hình test để giảm biến động, nhưng vẫn cần có kiểm thử riêng cho hành vi chuyển động nếu sản phẩm hỗ trợ.

## 3. Nhóm nguyên nhân từ thứ tự thực thi

Nhóm này xảy ra khi test ngầm dựa vào dữ liệu, cấu hình hoặc trạng thái được một test khác tạo ra. Khi suite chạy theo thứ tự quen thuộc, dependency có thể bị che khuất; khi runner xáo trộn test hoặc chia shard, lỗi mới xuất hiện.

### 3.1. Fixture và dữ liệu rò rỉ

Một test tạo user dùng chung nhưng không cleanup; test khác tìm user đó và giả định chỉ có một bản ghi. Khi test chạy theo thứ tự khác, user có thể chưa tồn tại hoặc có nhiều bản ghi cũ. Đây là dependency thứ tự.

Mỗi test nên tự tạo fixture cần thiết với ID riêng, không dùng kết quả do test khác tạo. Dữ liệu được chia sẻ nên bất biến và có quyền sở hữu rõ ràng. Cleanup chỉ xóa tài nguyên do test hiện tại tạo ra.

### 3.2. Trạng thái process và hook không được khôi phục

Test có thể thay đổi biến global, environment variable, mock, fake timer, module cache hoặc event listener. Nếu không khôi phục trong teardown, test tiếp theo sẽ quan sát trạng thái khác.

Ví dụ, một test bật fake timer nhưng không gọi `useRealTimers()`; test tiếp theo chờ promise hoặc timeout thật nên không bao giờ tiến triển. Một test khác thay `process.env.TZ` hoặc feature flag rồi quên khôi phục.

Hãy lưu giá trị cũ, khôi phục trong `finally` hoặc hook teardown và xác minh teardown chạy khi assertion fail. Với module state khó reset, cân nhắc chạy test trong process riêng hoặc dùng API reset module của runner một cách có kiểm soát.

### 3.3. Hook và thứ tự cleanup

`beforeAll`, `beforeEach`, `afterEach` và `afterAll` có phạm vi khác nhau. Một fixture tạo ở cấp suite có thể được nhiều test cùng sửa. Cleanup ở `afterAll` có thể chạy khi worker khác vẫn còn sử dụng tài nguyên dùng chung nếu phạm vi fixture được thiết kế sai.

Ghi lại thời điểm tạo và hủy fixture, kiểm tra test nào sở hữu dữ liệu và bảo đảm cleanup có phạm vi tương ứng. Tránh dùng hook toàn cục để tạo trạng thái có thể thay đổi cho tất cả test.

### 3.4. Phát hiện bằng randomization

Đảo ngược hoặc xáo trộn thứ tự là cách tìm dependency ẩn. Ghi lại seed, thuật toán và danh sách thứ tự thực tế. Nếu lỗi chỉ xuất hiện sau test A, hãy thử A rồi B và B rồi A, sau đó chạy B với fixture sạch. Nếu cần, thu hẹp nhóm test theo từng nửa để tìm test gây nhiễu.

Không sửa bằng cách cố định thứ tự suite trừ khi thứ tự là một phần của workflow tích hợp được mô tả rõ. Cố định thứ tự có thể che vấn đề và làm suite dễ hỏng khi thêm test.

## 4. Nhóm nguyên nhân từ thực thi đồng thời

Nhóm này thường lộ ra khi nhiều test, worker hoặc job cùng truy cập một tài nguyên có thể thay đổi. Kết quả phụ thuộc lịch xen kẽ của thao tác đọc, ghi, khóa và cleanup.

### 4.1. Tranh chấp dữ liệu dùng chung

Hai test cùng sửa một tài khoản, cùng đặt một sản phẩm cuối cùng hoặc cùng xóa một key cache. Một test có thể đọc trạng thái trước khi test kia ghi; sau đó cả hai cùng cho rằng điều kiện vẫn hợp lệ.

Biện pháp chính là cô lập dữ liệu theo test/run/worker. Khi nghiệp vụ thực sự yêu cầu cạnh tranh, dùng transaction, cập nhật nguyên tử hoặc cơ chế khóa phù hợp và viết integration test xác minh bất biến. Không dùng sleep để làm giảm xác suất hai thao tác trùng nhau.

### 4.2. Tài nguyên hạ tầng bị tranh chấp

Nhiều worker có thể cùng chiếm port, ghi một file, dùng cùng thư mục download, tiêu thụ connection pool, gọi API sandbox hoặc khởi động service trên cùng cổng. Điều này tạo lỗi chỉ xuất hiện khi chạy song song.

Mỗi worker nên có namespace, port hoặc thư mục tạm riêng. Với database, giới hạn connection và schema; với queue, dùng topic hoặc correlation ID; với file, tạo thư mục theo run ID và worker ID. Nếu không thể cô lập, giới hạn concurrency cho đúng nhóm test tranh chấp.

### 4.3. Race trong ứng dụng hoặc test harness

Một thao tác read-modify-write không nguyên tử có thể mất cập nhật. Một test có thể click nút hai lần vì event chưa được disable; hai request cùng tạo dữ liệu. Một promise nền có thể tiếp tục chạy sau khi test kết thúc và thay đổi trạng thái của test tiếp theo.

Hãy dùng trace, request ID và log có timestamp để dựng thứ tự đọc/ghi. Kiểm tra promise nào chưa được await, listener nào chưa được gỡ và tác vụ nào chưa được hủy. Ở tầng sản phẩm, dùng transaction, atomic update, idempotency hoặc lock theo yêu cầu nghiệp vụ. Ở tầng test, chờ đúng trạng thái và đóng tài nguyên sau mỗi test.

### 4.4. Quá tải do concurrency

Khi số worker tăng, backend hoặc runner có thể bị quá tải. Request chậm, browser khởi động lâu, database chạm giới hạn connection và timeout xuất hiện. Đây có thể là flaky test, nhưng cũng có thể là vấn đề hiệu năng thật của sản phẩm.

Đo CPU, RAM, throttling, database connection, queue depth, request latency và thời gian test theo worker. Tăng concurrency từng bước và so sánh. Nếu giảm worker làm test ổn định, đó là manh mối về tranh chấp hoặc capacity; bước tiếp theo là xác định tài nguyên cụ thể, không chỉ khóa suite ở một worker mãi mãi.

## 5. Nhóm nguyên nhân từ môi trường

Test có thể chạy trên cùng commit nhưng nhận môi trường khác nhau. Khác biệt này bao gồm phần mềm, cấu hình, dữ liệu, tài nguyên, mạng và dịch vụ bên ngoài.

### 5.1. Khác phiên bản runtime và browser

Node.js, Java, Python, browser engine, driver, font hoặc thư viện hệ thống có thể khác giữa local và CI. Khác biệt nhỏ trong timing, CSS, API hoặc serialization có thể làm test không ổn định.

Khóa phiên bản runtime và browser trong CI, lưu image/container digest và cập nhật có chủ đích. Khi lỗi chỉ xuất hiện trên một browser hoặc OS, giữ nguyên phiên bản và cấu hình đó khi tái hiện. Không chỉ ghi “Chrome” hoặc “Linux”; lưu version cụ thể.

### 5.2. Cấu hình, locale và feature flag

Environment variable thiếu hoặc khác giá trị, timezone, locale, encoding, feature flag và quyền truy cập có thể làm test đi vào nhánh khác. Ví dụ, một test dựa vào định dạng ngày `MM/DD/YYYY` nhưng CI dùng locale `vi-VN`; một feature flag chỉ bật trong staging; một token có quyền khác giữa hai runner.

Hãy quản lý cấu hình test tập trung, xác thực biến bắt buộc trước khi chạy và ghi allowlist metadata không nhạy cảm. Không dump toàn bộ environment vào log vì có thể lộ secret.

### 5.3. Dữ liệu môi trường và dịch vụ ngoài

Staging có thể chứa dữ liệu thay đổi do người khác, sandbox có quota, API bên thứ ba có rate limit hoặc service được deploy trong lúc test chạy. Test phụ thuộc dữ liệu thật sẽ khó tái lập.

Ưu tiên fixture riêng, service container hoặc mock ở đúng ranh giới khi mục tiêu không phải kiểm tra nhà cung cấp bên ngoài. Với test tích hợp bên ngoài, dùng tài khoản sandbox chuyên biệt, kiểm soát quota và ghi trạng thái dịch vụ. Health check trước suite giúp phân biệt `blocked` do môi trường với `fail` do sản phẩm.

### 5.4. Mạng và tài nguyên của runner

DNS, proxy, VPN, packet loss, độ trễ, CPU throttling, thiếu RAM, disk đầy hoặc cache miss có thể làm thời gian chạy dao động. Test có timeout sát ngưỡng sẽ dễ fail hơn trong các điều kiện này.

Thu thập latency và lỗi mạng, resource metrics và trạng thái runner. Đặt timeout theo phân bố thời gian thực tế có khoảng dự phòng. Không tăng timeout để che một runner liên tục bị OOM hoặc một dependency thường xuyên quá tải.

## 6. Bảng chẩn đoán theo dấu hiệu

Bảng sau giúp chọn phép thử đầu tiên. Đây là hướng điều tra, không phải kết luận tự động.

| Dấu hiệu quan sát | Nhóm nguyên nhân nên kiểm tra trước | Phép thử phân biệt |
|---|---|---|
| Pass khi chạy riêng, fail trong suite | Thứ tự / shared state | Chạy nhóm chứa test lỗi, đảo thứ tự, kiểm tra fixture và cleanup |
| Fail chỉ khi bật nhiều worker | Đồng thời / capacity | Chạy 1 worker rồi tăng dần; kiểm tra DB, file, port và queue |
| Fail sau một khoảng chờ ngắn hoặc CI chậm | Thời gian | Thay sleep bằng chờ điều kiện; ghi duration từng bước |
| Fail ở nửa đêm hoặc cuối tháng | Clock / timezone | Cố định clock, timezone và dữ liệu thời gian |
| Chỉ fail trên một browser/OS | Môi trường | Khóa version và so sánh engine, font, viewport, locale |
| Retry thường xuyên làm pass | Thời gian / race / môi trường | Giữ attempt đầu, so sánh request, seed, worker và resource metrics |
| Lỗi tăng khi chạy nhiều job trên staging | Capacity / dữ liệu môi trường | Giới hạn job, tách namespace và theo dõi service latency |
| Kết quả thay đổi sau deploy hoặc cập nhật dependency | Environment drift | So sánh commit, image digest, lockfile và cấu hình |

## 7. Quy trình điều tra có kiểm soát

Khi một test flaky được báo cáo, cần giữ nguyên bằng chứng của lần lỗi đầu tiên và thay đổi từng yếu tố để tìm nguyên nhân.

1. **Đóng băng thông tin lần chạy:** lưu run ID, commit, test ID, attempt, seed, browser/version, OS, worker, shard, locale, timezone, dữ liệu và artifact.
2. **Xác nhận hiện tượng:** chạy lại cùng commit và cấu hình; ghi số lần pass/fail, không chỉ kết quả cuối.
3. **Tách phạm vi:** chạy test riêng, chạy trong suite, đảo thứ tự và chạy randomization có seed.
4. **Kiểm tra concurrency:** chạy một worker, sau đó tăng từng bước; giữ nguyên dữ liệu và thứ tự khi so sánh.
5. **Kiểm tra timing:** ghi thời gian từng thao tác, request và assertion; tìm sleep cố định, polling sai và tác vụ nền chưa hoàn tất.
6. **Kiểm tra môi trường:** so sánh browser, runtime, image, cấu hình, locale, network và service health.
7. **Lập giả thuyết và xác nhận:** chọn một thay đổi nhỏ để kiểm tra giả thuyết; ghi kết quả trước/sau.
8. **Sửa nguyên nhân:** cô lập dữ liệu, đồng bộ thao tác, chuẩn hóa môi trường hoặc sửa lỗi sản phẩm.
9. **Chạy xác minh:** tái hiện điều kiện lỗi, chạy lại suite liên quan và theo dõi tỷ lệ flaky trong CI.

Tránh đổi đồng thời seed, worker, browser, timeout và dữ liệu. Nếu thay nhiều biến cùng lúc, kết quả xanh không cho biết nguyên nhân nào đã được xử lý.

## 8. Thiết kế test giảm biến động theo thời gian

Test nên chờ theo trạng thái, kiểm soát clock và không dựa vào lịch chạy bên ngoài. Một số thực hành:

- Chờ locator visible/enabled hoặc trạng thái nghiệp vụ thay vì sleep cố định.
- Dùng timeout có giới hạn cho từng thao tác và test; ghi rõ thao tác đã timeout.
- Tiêm clock cho logic ngày tháng và dùng fake timer có teardown chắc chắn.
- Chờ response hoặc event cụ thể; không chờ một URL chung nếu có nhiều request cùng loại.
- Đợi tác vụ nền hoàn tất theo contract, không suy đoán bằng khoảng thời gian.
- Tránh assertion trên animation hoặc nội dung chưa ổn định; cấu hình reduced motion khi phù hợp.
- Không dùng thời gian hiện tại để tạo dữ liệu nếu không cần; dùng timestamp cố định trong fixture.

Ví dụ polling có giới hạn cho một trạng thái bất đồng bộ:

```ts
async function waitForStatus(
  readStatus: () => Promise<string>,
  expected: string,
  timeoutMs: number,
): Promise<void> {
  const deadline = performance.now() + timeoutMs;

  while (performance.now() < deadline) {
    if (await readStatus() === expected) return;
    await new Promise((resolve) => setTimeout(resolve, 200));
  }

  throw new Error(`Status did not become ${expected} within ${timeoutMs} ms`);
}
```

Đây là helper minh họa. Trong dự án thật, cần hỗ trợ cancellation, log trạng thái cuối và backoff phù hợp; nếu API có event hoặc subscription thì ưu tiên chờ event thay vì polling. `performance.now()` được dùng để tính deadline đơn điệu, không bị thay đổi bởi việc đồng hồ hệ thống được điều chỉnh.

## 9. Thiết kế test giảm dependency thứ tự

- Mỗi test tự tạo dữ liệu và trạng thái cần thiết.
- Dùng ID riêng theo run/test/attempt cho dữ liệu có thể thay đổi.
- Fixture có phạm vi rõ: per-test, per-worker, per-suite hoặc bất biến toàn run.
- Restore mock, timer, listener, environment variable và global state.
- Cleanup chỉ tài nguyên do test sở hữu và phải an toàn khi gọi lặp.
- Không để test dùng kết quả hoặc bản ghi do test khác tạo.
- Dùng randomization và chạy đảo thứ tự định kỳ để phát hiện dependency mới.
- Nếu workflow có nhiều bước phụ thuộc nhau, biểu diễn trong cùng một test scenario có chủ đích.

Test suite không cần mọi test phải hoàn toàn không có quan hệ. Một test workflow có thể có nhiều bước nối tiếp vì đó là hành vi cần xác minh. Điều cần tránh là các test case độc lập ngầm dựa vào trạng thái do test khác để lại.

## 10. Thiết kế test an toàn khi chạy song song

- Tách database schema, tenant, queue topic, cache key và thư mục tạm theo run hoặc worker.
- Dùng transaction, atomic update hoặc lock khi nghiệp vụ yêu cầu bảo vệ cập nhật đồng thời.
- Cấp port động hoặc container riêng cho service cần cách ly.
- Giới hạn connection pool và số worker theo capacity của dependency.
- Không chia sẻ tài khoản có thể thay đổi giữa các test chạy đồng thời.
- Await mọi promise và dừng tác vụ nền trước khi test kết thúc.
- Tránh teardown của một worker xóa tài nguyên worker khác đang sử dụng.
- Tăng concurrency từng bước và theo dõi CPU, RAM, DB latency, queue depth và request rate.

Nếu không thể cô lập một tài nguyên, serialize đúng nhóm test cần thiết và ghi rõ lý do. Đừng giảm toàn bộ suite xuống một worker nếu chỉ một nhóm test có shared resource.

## 11. Chuẩn hóa môi trường và điều kiện chạy

Một lần chạy có thể tái lập cần ghi và kiểm soát các giá trị sau:

| Nhóm | Thông tin nên khóa hoặc ghi nhận |
|---|---|
| Mã nguồn | Commit SHA, branch, test version |
| Runtime | Node/Java/.NET version, package lockfile, OS/container image digest |
| Browser | Engine, product/version, driver và device profile |
| Cấu hình | Feature flag, biến môi trường allowlist, locale, timezone, encoding |
| Dữ liệu | Fixture version, seed, namespace, trạng thái ban đầu |
| Lịch chạy | Worker, shard, thứ tự test, retry, timeout |
| Tài nguyên | CPU quota, RAM limit, disk, network/proxy và tải runner |
| Dependency | Service version, health, quota và trạng thái sandbox |

Khóa phiên bản giúp tái hiện một điều kiện cụ thể, nhưng vẫn cần kế hoạch cập nhật browser/runtime có chủ đích để phát hiện lỗi tương thích với phiên bản mới. Không giữ môi trường cũ mãi chỉ để test luôn xanh.

## 12. Quản lý retry và quarantine

Retry có thể giúp pipeline tiếp tục khi lỗi tạm thời, nhưng không phải biện pháp sửa flaky. Mỗi attempt cần được lưu với seed, thời gian, worker, trạng thái và artifact. Nếu lần đầu fail rồi retry pass, đánh dấu test flaky và tạo dữ liệu điều tra.

Quarantine có thể dùng tạm thời cho test gây nhiễu nghiêm trọng, nhưng cần:

- Lý do và bằng chứng vì sao test được quarantine.
- Owner chịu trách nhiệm xử lý.
- Ngày bắt đầu và thời hạn xem xét lại.
- Phạm vi test bị loại khỏi gate phát hành và rủi ro được chấp nhận.
- Cách chạy riêng hoặc chạy nightly để tiếp tục thu thập dữ liệu.
- Điều kiện gỡ quarantine và người xác nhận.

Không xóa test flaky hoặc bỏ qua vô thời hạn. Nếu test kiểm tra luồng trọng yếu, cần đánh giá biện pháp kiểm thử thay thế trong thời gian quarantine.

## 13. Theo dõi tỷ lệ flaky và hiệu quả sửa lỗi

Theo dõi theo test, browser, worker, môi trường và loại nguyên nhân để tìm điểm nóng. Một số chỉ số hữu ích:

- Tỷ lệ test có kết quả khác nhau giữa các attempt trong cùng điều kiện.
- Tỷ lệ pass ngay lần đầu so với pass sau retry.
- Số lần fail theo timing, order, concurrency hoặc environment.
- Tỷ lệ test quarantined và tuổi trung bình của quarantine.
- Thời gian điều tra và thời gian từ phát hiện đến sửa.
- Tỷ lệ tái xuất hiện sau khi defect được đóng.
- Thời gian pipeline và chi phí tài nguyên trước/sau khi sửa.

Định nghĩa mẫu số rõ ràng. Ví dụ, `flaky rate` có thể tính số test có ít nhất một lần kết quả không nhất quán chia cho tổng test đã chạy trong khoảng thời gian. Một số tổ chức tính theo số attempt; cần ghi rõ cách tính để so sánh qua thời gian. Không dùng một lần retry pass làm bằng chứng rằng test đã ổn định.

## 14. Ví dụ ma trận chẩn đoán

Giả sử test `checkout-submit` fail không ổn định. Nhóm có thể chạy các phép thử sau và lưu kết quả:

| Thử nghiệm | Thay đổi có kiểm soát | Nếu lỗi biến mất hoặc xuất hiện, cần xem xét |
|---|---|---|
| Chạy riêng | Chỉ chạy `checkout-submit` với fixture sạch | Dependency từ test khác hoặc chính test |
| Đảo thứ tự | Chạy test nghi vấn trước/sau `checkout-submit` | Shared state, setup hoặc cleanup |
| Một worker | Giữ dữ liệu, giảm worker xuống 1 | Race hoặc capacity khi chạy song song |
| Nhiều worker | Tăng worker từng bước | Tranh chấp DB, queue, port, file hoặc CPU/RAM |
| Chờ theo điều kiện | Thay sleep bằng response/state assertion | Timing và eventual consistency |
| Cố định clock/locale | Khóa thời gian và vùng | Date boundary, timezone hoặc format |
| Khóa runtime/browser | Dùng đúng image và version của lần lỗi | Environment drift |
| Tải thấp/cao | Chạy trên runner nhàn và runner bận | Resource contention hoặc lỗi hiệu năng |

Chỉ thay một chiều trong mỗi phép thử. Ghi lại cả kết quả âm tính, vì nó giúp loại bỏ giả thuyết. Khi đã tìm được điều kiện tối thiểu, tạo test hồi quy hoặc test harness tái hiện chính điều kiện đó.

## 15. Checklist phân loại và xử lý

- [ ] Đã xác nhận các lần chạy có cùng commit, dữ liệu và cấu hình cần thiết.
- [ ] Đã lưu attempt đầu tiên, retry, seed, thứ tự và artifact.
- [ ] Đã xem xét nguyên nhân từ thời gian: sleep, timeout, clock, async và eventual consistency.
- [ ] Đã xem xét nguyên nhân từ thứ tự: fixture, hook, global state và cleanup.
- [ ] Đã xem xét nguyên nhân từ đồng thời: shared data, lock, port, queue và capacity.
- [ ] Đã xem xét nguyên nhân từ môi trường: runtime, browser, locale, config, network và service.
- [ ] Đã thay đổi từng yếu tố để kiểm tra giả thuyết.
- [ ] Đã sửa tại nguồn thay vì chỉ tăng timeout hoặc retry.
- [ ] Đã chạy lại đúng điều kiện gây lỗi và bộ hồi quy liên quan.
- [ ] Nếu quarantine, có owner, lý do, hạn xem xét và phạm vi rủi ro.
- [ ] Có metric để xác nhận tỷ lệ flaky giảm mà thời gian pipeline vẫn hợp lý.

Nhóm nguyên nhân từ thời gian, thứ tự, đồng thời và môi trường cung cấp một khung thực tế để điều tra flaky test. Khi nhóm lưu đầy đủ điều kiện chạy, thay đổi từng biến có kiểm soát và sửa đúng nguồn biến động, test sẽ ổn định hơn mà vẫn phản ánh được các rủi ro thật của sản phẩm và môi trường vận hành.
