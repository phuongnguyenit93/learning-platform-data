# Phân bổ tài nguyên cho unit test, integration test và UI test

Một pipeline kiểm thử có thể chạy chậm dù từng test đều nhanh. Nguyên nhân thường nằm ở cách phân phối tài nguyên: quá nhiều worker cùng khởi chạy browser, nhiều integration test tranh chấp một cơ sở dữ liệu, hoặc unit test bị xếp hàng sau những tác vụ nặng. Nếu mọi loại test dùng chung một cấu hình worker và một loại runner, nhóm dễ gặp tình trạng thiếu CPU, cạn RAM, quá tải dịch vụ phụ thuộc và thời gian phản hồi khó dự đoán.

Phân bổ tài nguyên hiệu quả bắt đầu từ chi phí và rủi ro của từng loại test. Unit test thường nhẹ và có thể chạy song song rộng; integration test cần tài nguyên cho database, queue hoặc service; UI test cần browser, bộ nhớ và môi trường giao diện nên số worker thường thấp hơn. Mục tiêu là rút ngắn thời gian phản hồi mà vẫn giữ kết quả ổn định, có thể tái lập và truy vết.

## 1. Hiểu nhu cầu tài nguyên của từng loại test

Ba loại test sử dụng tài nguyên theo cách khác nhau. Không nên chỉ dựa vào số lượng test để chia worker; cần xét thời gian chạy, mức tiêu thụ tài nguyên và mức độ tranh chấp.

| Loại test | Tài nguyên chính | Đặc điểm | Cách phân bổ thường phù hợp |
|---|---|---|---|
| Unit test | CPU, RAM của tiến trình test | Nhiều test nhỏ, ít phụ thuộc mạng và dịch vụ ngoài | Nhiều worker, chia theo file hoặc test độc lập |
| Integration test | CPU, RAM, database, connection pool, queue, cache, network | Setup môi trường tốn thời gian; nhiều test có thể dùng chung service | Worker vừa phải, giới hạn theo năng lực dịch vụ và mức cô lập dữ liệu |
| UI test | CPU, RAM cho browser, GPU/display nếu có, network, backend test | Mỗi browser context hoặc browser process có chi phí đáng kể | Ít worker hơn, chia shard theo thời gian chạy và browser/project |

Unit test thường có thể chạy với concurrency cao vì mỗi test kiểm tra một đơn vị mã và dùng mock hoặc fixture nhẹ. Tuy vậy, test vẫn có thể tiêu thụ nhiều RAM nếu nạp module lớn, tạo cấu trúc dữ liệu lớn hoặc chạy compiler/transpiler trong mỗi worker.

Integration test phải khởi tạo hoặc truy cập thành phần thật. Một nhóm test có thể dùng chung PostgreSQL, Redis, message broker, container hoặc API sandbox. Nếu số worker vượt quá connection limit hoặc năng lực xử lý của dịch vụ, thời gian chạy tăng và lỗi timeout xuất hiện dù ứng dụng không có regression.

UI test thường khởi chạy browser, tải trang, tạo context, ảnh chụp và trace. Một worker UI có thể sử dụng bộ nhớ lớn hơn nhiều worker unit test. Chạy nhiều browser cùng lúc có thể làm máy CI thiếu RAM, tăng thời gian garbage collection hoặc khiến các test tranh chấp CPU và backend.

## 2. Đo năng lực thực tế trước khi chọn số worker

Không lấy số CPU hoặc RAM của máy host làm giới hạn duy nhất. Runner có thể chạy trong container với CPU quota và memory limit thấp hơn máy vật lý. Trước khi cấu hình concurrency, xác định:

- Số CPU hiệu dụng mà tiến trình trong container được phép dùng.
- Giới hạn RAM và mức RAM còn lại sau khi dành cho hệ điều hành, runner, logging và dịch vụ nền.
- Số connection database, queue consumer, browser process và request đồng thời được phép.
- Khả năng của dịch vụ phụ thuộc: CPU, RAM, connection pool, throughput, quota và giới hạn rate.
- Số job khác chạy đồng thời trên cùng runner hoặc cùng môi trường test.
- Thời gian setup, teardown, khởi động container và tạo dữ liệu cho mỗi worker.

Đo cả lúc tải bình thường và lúc nhiều job chạy đồng thời. Một runner riêng có thể chạy nhanh với tám worker nhưng chậm đáng kể khi bốn job cùng sử dụng chung database. Số liệu ở trạng thái tải thật có giá trị hơn cấu hình dựa trên máy phát triển.

### Ước tính giới hạn worker

Có thể ước tính giới hạn ban đầu bằng CPU và RAM:

\[
W_{max} = \min\left(\left\lfloor\frac{C_{usable}}{C_{worker}}\right\rfloor,
\left\lfloor\frac{M_{usable}}{M_{worker}}\right\rfloor,
W_{dependency}\right)
\]

Trong đó:

- `C_usable` là số CPU hiệu dụng dành cho job sau khi trừ phần dự phòng.
- `C_worker` là mức CPU mục tiêu trung bình cho một worker.
- `M_usable` là RAM còn lại cho các worker.
- `M_worker` là RAM ước tính cho một worker ở tải đại diện.
- `W_dependency` là giới hạn do database, service, quota hoặc tài nguyên dùng chung áp đặt.

Đây là cách ước lượng điểm bắt đầu, không phải công thức bảo đảm throughput. Worker có thể có mức tiêu thụ tài nguyên khác nhau theo thời điểm; hãy kiểm chứng bằng thử nghiệm tải và theo dõi mức sử dụng thực tế. Để tránh swap hoặc OOM, luôn dành phần dự phòng cho peak memory và tác vụ phụ trợ.

Ví dụ minh họa: runner có 8 vCPU hiệu dụng và 16 GB RAM. Sau khi dành 2 GB cho hệ điều hành, agent và báo cáo, còn khoảng 14 GB cho test. Nếu một browser worker có thể dùng khoảng 1,5 GB ở thời điểm cao, giới hạn RAM lý thuyết là 9 worker; nhưng CPU và backend có thể chỉ chịu được 2–4 worker. Do đó, bắt đầu UI test với 2 worker, đo tải và tăng dần sẽ an toàn hơn việc bật 9 worker theo phép chia RAM.

## 3. Phân bổ riêng cho unit test

Unit test thường là lớp kiểm thử có số lượng lớn và thời gian phản hồi ngắn. Nên tận dụng concurrency để chạy nhiều test độc lập, nhưng cần theo dõi CPU, memory và thời gian khởi tạo worker.

Các nguyên tắc hữu ích:

- Chạy unit test trên runner nhỏ hoặc job riêng để không phải chờ browser và service container khởi động.
- Bắt đầu với số worker gần số CPU hiệu dụng, sau đó điều chỉnh theo peak memory và thời gian thực tế.
- Chia test theo file hoặc nhóm có thời gian chạy tương đối cân bằng.
- Dùng fixture nhẹ và khởi tạo dữ liệu ngay trong test; tránh nạp toàn bộ dữ liệu lớn cho mỗi worker.
- Tránh ghi nhiều worker vào cùng một tệp tạm hoặc biến global dùng chung.
- Giới hạn concurrency nếu test tạo nhiều tiến trình con, compile code hoặc tiêu thụ RAM lớn.

Ví dụ cấu hình Jest:

```ts
// jest.config.ts
import type { Config } from 'jest';

const config: Config = {
  maxWorkers: process.env.CI ? 4 : '50%',
  testTimeout: 10_000,
  clearMocks: true,
  restoreMocks: true,
};

export default config;
```

`maxWorkers` giới hạn số worker chạy test song song. Giá trị `4` chỉ là ví dụ; cần đặt theo CPU quota, RAM và số job chạy đồng thời trên runner. Nếu test đơn giản nhưng thời gian khởi tạo worker chiếm tỷ lệ lớn, tăng worker có thể không cải thiện nhiều. Đo tổng thời gian suite và peak memory trước khi tăng.

Không nên ép unit test chạy song song nếu test có trạng thái global hoặc phụ thuộc thứ tự. Trước khi tăng worker, sửa test để cô lập filesystem, environment variable, fake timer, module mock và dữ liệu. Chạy song song là cách phát hiện một số dependency ẩn, nhưng pipeline cần ổn định trước khi dùng concurrency cao làm mặc định.

## 4. Phân bổ cho integration test

Integration test cần cân bằng giữa concurrency của test runner và năng lực của dịch vụ phụ thuộc. Một test có thể dùng nhiều connection database, tạo queue message, gọi service container hoặc chờ tác vụ nền. Số worker cần dựa trên giới hạn của toàn bộ cụm dịch vụ, không chỉ CPU của runner.

Trước khi chạy, xác định:

- Số connection tối đa của database và connection pool của ứng dụng.
- Số schema, database hoặc namespace có thể tạo cho từng worker.
- Số container hoặc service instance cần khởi động và RAM của chúng.
- Throughput của queue, số consumer và thời gian xử lý message.
- Rate limit của API sandbox hoặc dịch vụ bên ngoài.
- Chi phí seed dữ liệu, migration, cleanup và reset trạng thái.

Nếu database cho phép 40 connection, ứng dụng test dùng 5 connection mỗi worker và các dịch vụ khác cần 10 connection, giới hạn worker theo database sẽ là 6. Tuy nhiên, nên dành thêm khoảng dự phòng vì connection có thể tăng đột biến hoặc bị giữ trong transaction. Con số này chỉ là phép tính minh họa; cần đo số connection thực tế và kiểm tra connection leak.

### Cô lập tài nguyên dùng chung

Khi có thể, cấp namespace riêng cho mỗi worker hoặc test run:

- Database schema riêng theo `runId` và `workerId`.
- Prefix riêng cho key Redis và queue topic.
- Tên bucket hoặc thư mục tạm riêng.
- Tài khoản và dữ liệu fixture riêng cho từng worker.
- Cổng động hoặc địa chỉ riêng cho service container.

Nếu không thể tạo môi trường riêng, dùng transaction rollback hoặc fixture có ID duy nhất, giới hạn concurrency và quy định rõ test nào được phép truy cập dữ liệu dùng chung. Không dựa vào thứ tự test để một test tạo dữ liệu cho test khác.

### Khởi động service một lần hay theo worker

Khởi động service container một lần cho cả suite giúp giảm thời gian setup, nhưng tăng nguy cơ tranh chấp dữ liệu và trạng thái. Khởi động riêng theo worker giúp cô lập tốt hơn nhưng tiêu thụ RAM, CPU và thời gian khởi tạo. Chọn theo chi phí của service và khả năng cô lập bên trong service.

Ví dụ: một PostgreSQL container có thể dùng chung cho nhiều worker nếu mỗi worker có schema riêng và pool được giới hạn. Một message broker dùng chung có thể cần topic riêng hoặc consumer group riêng. Nếu service không hỗ trợ namespace, cân nhắc giảm concurrency hoặc tạo instance riêng cho nhóm test quan trọng.

## 5. Phân bổ cho UI test

UI test thường là lớp đắt nhất về tài nguyên. Browser cần RAM cho process, tab, context, JavaScript heap, ảnh, font và video. Ngoài browser, mỗi worker còn tạo request đến backend và có thể chạy server hoặc fixture riêng.

Để phân bổ hiệu quả:

- Dùng runner có RAM đủ lớn và CPU ổn định; tránh đặt quá nhiều browser worker trên máy nhỏ.
- Bắt đầu với 1–2 worker trên runner nhỏ, đo peak memory rồi tăng dần.
- Tách browser project hoặc thiết bị thành job riêng khi cần cô lập tài nguyên.
- Dùng shard để chia suite lớn theo thời gian chạy, không chỉ chia đều số lượng test.
- Chỉ bật video, trace và screenshot theo chính sách cần thiết để kiểm soát dung lượng và I/O.
- Dùng dữ liệu và tài khoản riêng cho từng worker để tránh race condition ở backend.
- Giới hạn số browser matrix chạy đồng thời trên toàn pipeline, không chỉ trong một job.

Ví dụ Playwright Test:

```ts
import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  workers: process.env.CI ? 2 : undefined,
  fullyParallel: true,
  retries: process.env.CI ? 1 : 0,
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
    {
      name: 'firefox',
      use: { ...devices['Desktop Firefox'] },
    },
    {
      name: 'webkit',
      use: { ...devices['Desktop Safari'] },
    },
  ],
});
```

`workers` là số worker tối đa cho một test run; không có nghĩa toàn bộ ba browser project chỉ dùng hai browser process trong mọi cấu hình. Số browser hoạt động thực tế còn phụ thuộc project scheduling, shard, retry và cách chạy job. Nếu mỗi browser chạy trong một job ma trận riêng, giới hạn worker được áp dụng cho từng job; tổng tải của pipeline là tổng của tất cả job đang chạy. Cần đặt concurrency ở cả cấp pipeline để tránh nhân số worker vượt năng lực runner và backend.

`fullyParallel` cho phép runner phân phối test trong file song song khi cấu trúc test hỗ trợ. Chỉ bật khi fixture và trạng thái được cô lập. Nếu test chia sẻ tài khoản, dữ liệu hoặc server state, cần sửa isolation trước khi tăng mức song song.

## 6. Tránh nhân concurrency ở nhiều tầng

Một lỗi phổ biến là chỉ giới hạn worker trong test runner mà quên concurrency ở cấp pipeline. Tổng số tiến trình có thể được tính gần đúng bằng:

\[
W_{total} = J \times S \times W
\]

Trong đó `J` là số job cùng chạy, `S` là số shard hoặc project process trên mỗi job, và `W` là số worker trong mỗi process. Công thức này là ước lượng; runner có thể lập lịch project khác nhau, nhưng nó giúp nhận diện nguy cơ nhân tải.

Ví dụ: 3 browser job, mỗi job chạy 4 shard và mỗi shard có 3 worker có thể tạo tối đa 36 worker test đồng thời. Nếu mỗi worker UI khởi chạy browser, backend có thể nhận hàng chục luồng thao tác cùng lúc. Giảm `workers` trong từng job chưa chắc đủ nếu số job ma trận và shard quá lớn.

Hãy kiểm soát concurrency ở nhiều cấp:

- Pipeline: giới hạn số job đồng thời hoặc dùng concurrency group phù hợp.
- Matrix: đặt `max-parallel` để giới hạn số phần tử ma trận chạy cùng lúc.
- Shard: giới hạn số shard đang hoạt động trên cùng môi trường.
- Test runner: đặt worker theo CPU, RAM và tài nguyên phụ thuộc.
- Dịch vụ: giới hạn connection pool, request rate và số tác vụ nền.

Nếu unit, integration và UI test dùng chung một runner pool, hãy cân nhắc runner label hoặc queue riêng. Điều này giúp browser job không chiếm hết slot khiến unit test nhẹ phải chờ lâu.

## 7. Chia tầng pipeline để cân bằng tốc độ và độ phủ

Một pipeline thường chạy unit test trước để phát hiện lỗi nhanh. Khi unit test đạt, integration và UI test có thể chạy song song nếu còn đủ năng lực runner. Với thay đổi rủi ro cao, có thể tăng phạm vi UI hoặc chạy browser matrix đầy đủ trước phát hành.

| Giai đoạn | Bộ test | Tài nguyên ưu tiên | Mục tiêu |
|---|---|---|---|
| Pull request sớm | Unit test và static checks | Nhiều worker CPU, runner nhẹ | Phản hồi nhanh về lỗi logic |
| Pull request sau unit | Integration test quan trọng | Runner có service/database, concurrency giới hạn | Xác minh hợp đồng và luồng tích hợp |
| Pull request hoặc nightly | UI smoke trên browser chính | Runner nhiều RAM, ít browser worker | Kiểm tra luồng người dùng trọng yếu |
| Nightly hoặc trước release | UI regression, browser matrix, thiết bị | Nhiều runner chuyên dụng, matrix có max-parallel | Tăng độ phủ tương thích |
| Theo thay đổi | Test mở rộng cho component bị tác động | Tài nguyên theo loại test liên quan | Giảm chi phí mà vẫn giữ rủi ro trong tầm kiểm soát |

Không có tỷ lệ unit/integration/UI cố định phù hợp với mọi sản phẩm. Một hệ thống backend nhiều giao thức có thể cần nhiều integration test hơn; một sản phẩm web có luồng người dùng phức tạp có thể cần UI coverage trọng điểm. Hãy quyết định dựa trên rủi ro, độ tin cậy của từng tầng và chi phí bảo trì.

### Ví dụ pipeline GitHub Actions

Ví dụ sau cho thấy unit test chạy trước, sau đó integration và UI test có thể chạy độc lập trên runner phù hợp. Đây là cấu trúc minh họa; tên runner, service và lệnh cần thay theo dự án.

```yaml
jobs:
  unit:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: 22
          cache: npm
      - run: npm ci
      - run: npm run test:unit -- --maxWorkers=4

  integration:
    needs: unit
    runs-on: [self-hosted, integration]
    steps:
      - uses: actions/checkout@v4
      - run: npm ci
      - run: npm run test:integration -- --workers=2

  ui:
    needs: unit
    runs-on: [self-hosted, browser]
    strategy:
      fail-fast: false
      max-parallel: 2
      matrix:
        browser: [chromium, firefox, webkit]
    steps:
      - uses: actions/checkout@v4
      - run: npm ci
      - run: npx playwright install ${{ matrix.browser }}
      - run: npx playwright test --project=${{ matrix.browser }} --workers=2
```

Với cấu hình này, integration và UI bắt đầu sau khi unit hoàn tất và có thể chạy đồng thời. `max-parallel: 2` giới hạn số browser matrix job chạy cùng lúc. Nếu mỗi UI job dùng hai worker, tối đa bốn UI worker hoạt động đồng thời trong matrix này, chưa tính job khác trên cùng runner pool. Hãy tính cả integration job và các pipeline khác dùng chung backend trước khi chọn giá trị.

## 8. Cân bằng shard theo thời gian chạy

Chia đều số lượng test không đảm bảo các shard hoàn tất cùng lúc. Một shard có 20 test nhỏ có thể xong trước shard có 10 test UI nặng. Nếu một shard kéo dài hơn hẳn, runner còn lại có thể rảnh trong khi pipeline vẫn phải chờ shard cuối.

Để cân bằng:

1. Lưu thời gian chạy theo test qua nhiều lần chạy.
2. Chia nhóm theo tổng thời gian dự kiến thay vì số test.
3. Đưa test dài vào các shard khác nhau để tránh dồn đuôi thời gian.
4. Cập nhật phân bổ khi test mới được thêm hoặc thời gian thay đổi đáng kể.
5. Giữ test phụ thuộc cùng một fixture hoặc tài nguyên trong nhóm phù hợp, nếu việc tách ra làm tăng chi phí setup.

Các runner có thể hỗ trợ sharding theo index hoặc test duration. Nếu tự chia shard, lưu phiên bản thuật toán và danh sách test của từng shard để tái hiện kết quả. Khi retry, giữ định danh test và dữ liệu riêng để test không bị chuyển shard theo cách làm thay đổi điều kiện.

## 9. Quản lý dữ liệu, fixture và dịch vụ dùng chung

Tăng worker có thể làm test nhanh hơn nhưng cũng tăng nguy cơ xung đột dữ liệu. Trước khi tăng concurrency, xác nhận mỗi test hoặc worker có thể:

- Tạo dữ liệu với định danh duy nhất.
- Không phụ thuộc test khác đã tạo dữ liệu trước đó.
- Không ghi đè tệp hoặc key dùng chung.
- Dọn tài nguyên sau khi test kết thúc, kể cả khi thất bại hoặc bị hủy.
- Khôi phục mock, clock, environment variable và trạng thái global.
- Dùng transaction, namespace hoặc database riêng khi phù hợp.

Với service container, cần phân biệt tài nguyên dùng chung an toàn và trạng thái cần cô lập. Một container database có thể dùng chung nếu schema được tách. Một browser binary có thể dùng chung trên máy nhưng mỗi test context cần độc lập. Một tài khoản đăng nhập dùng chung có thể không an toàn nếu test thay đổi hồ sơ, quyền hoặc session.

Nếu không thể cô lập hoàn toàn, giới hạn concurrency ở nhóm test có tranh chấp và ghi rõ lý do. Đây nên là giới hạn có chủ đích, có người chịu trách nhiệm và được xem xét lại khi hệ thống thay đổi.

## 10. Theo dõi và điều chỉnh phân bổ

Không nên tối ưu theo cảm giác hoặc chỉ theo tổng thời gian pipeline. Theo dõi các chỉ số ở cả runner và dịch vụ phụ thuộc:

| Chỉ số | Dùng để đánh giá |
|---|---|
| Thời gian chờ runner/job queue | Thiếu runner capacity hay concurrency quá cao |
| CPU utilization và throttling | Worker bị giới hạn CPU hoặc tranh chấp CPU |
| Peak RSS / memory pressure / OOM | Số worker vượt khả năng RAM |
| Database connections và query latency | Integration test gây quá tải DB hoặc connection pool |
| Queue depth và processing latency | Tác vụ nền bị dồn hoặc consumer không đủ |
| Browser startup và test duration p50/p95 | UI worker, fixture hoặc shard mất cân bằng |
| Tỷ lệ flaky/timeout theo worker | Tranh chấp tài nguyên hoặc trạng thái dùng chung |
| Chi phí runner trên mỗi lần chạy xanh | Hiệu quả sử dụng tài nguyên và chi phí vận hành |

Thử nghiệm thay đổi worker theo từng bước. Ví dụ chạy cùng một bộ test với 1, 2, 3 và 4 worker; ghi tổng thời gian, peak RAM, CPU throttling, lỗi và số lần retry. Nếu tăng worker từ 2 lên 4 chỉ giảm thời gian 5% nhưng RAM gần chạm giới hạn và flaky tăng, cấu hình 2 worker có thể phù hợp hơn.

Đặt cảnh báo khi runner bị OOM, CPU throttling kéo dài, DB connection gần chạm giới hạn hoặc thời gian suite vượt ngưỡng. Khi pipeline chậm, phân biệt thời gian chờ slot, thời gian setup, thời gian test thực tế và thời gian upload artifact. Mỗi phần cần cách xử lý khác nhau.

## 11. Checklist phân bổ tài nguyên

- [ ] Đã phân loại unit, integration và UI test theo nhu cầu CPU, RAM, I/O và service.
- [ ] Đã đo CPU quota, memory limit và tài nguyên còn lại của runner.
- [ ] Số worker được chọn theo giới hạn nhỏ nhất giữa CPU, RAM và dịch vụ phụ thuộc.
- [ ] Unit test có concurrency cao phù hợp với isolation và peak memory.
- [ ] Integration test có giới hạn connection, queue, container và namespace.
- [ ] UI test có giới hạn browser worker và matrix concurrency.
- [ ] Tổng concurrency của job, matrix, shard và worker không vượt capacity.
- [ ] Test có dữ liệu và tài nguyên riêng khi chạy song song.
- [ ] Shard được cân bằng theo thời gian chạy thực tế.
- [ ] Artifact, trace và video được tính vào dung lượng và I/O của runner.
- [ ] Đã theo dõi CPU, RAM, DB, queue, duration và flaky rate.
- [ ] Thay đổi concurrency được thử nghiệm, ghi nhận và xem xét định kỳ.

Phân bổ tài nguyên tốt không có nghĩa là luôn dùng tối đa worker. Nó có nghĩa là mỗi loại test nhận đúng năng lực cần thiết, dịch vụ phụ thuộc không bị quá tải và pipeline phản hồi trong thời gian có thể dự đoán. Khi kết hợp đo lường, cô lập test, giới hạn concurrency ở mọi tầng và cân bằng shard theo dữ liệu, nhóm có thể tăng throughput mà vẫn giữ kết quả kiểm thử ổn định và tái lập.
