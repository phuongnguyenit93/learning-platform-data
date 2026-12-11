# Đổi seed hoặc đảo thứ tự có chủ đích để tìm dependency ẩn

Một test có thể luôn xanh khi chạy riêng nhưng thất bại khi chạy cùng cả suite. Có khi test chỉ xanh nếu chạy sau một test khác, chỉ lỗi khi chạy trên worker thứ hai, hoặc chỉ thất bại với một bộ dữ liệu ngẫu nhiên nhất định. Những hiện tượng này thường cho thấy test đang phụ thuộc vào trạng thái dùng chung, thứ tự thực thi, thời gian, dữ liệu hoặc môi trường mà chính nó không khai báo.

Đổi seed và thay đổi thứ tự chạy là cách chủ động tìm những dependency như vậy. Seed giúp tạo lại một chuỗi lựa chọn ngẫu nhiên; đảo thứ tự làm lộ giả định về việc test nào đã chuẩn bị trạng thái trước đó. Khi lưu đủ thông tin của lần chạy, nhóm có thể tái hiện lỗi, tìm test gây nhiễu và sửa nguyên nhân để suite ổn định hơn.

## 1. Dependency ẩn trong test suite là gì?

Một test độc lập phải tự chuẩn bị dữ liệu và trạng thái mà nó cần, thực hiện hành động, kiểm tra kết quả rồi dọn dẹp tài nguyên do mình tạo ra. Dependency ẩn xuất hiện khi kết quả của test phụ thuộc vào điều kiện do test khác, tiến trình khác hoặc môi trường bên ngoài tạo ra mà điều kiện đó không được khai báo rõ.

| Dependency ẩn | Biểu hiện thường gặp | Nguyên nhân có thể |
|---|---|---|
| Thứ tự test | Test B chỉ chạy xanh sau test A | A tạo tài khoản, cấu hình, cache hoặc bản ghi mà B ngầm sử dụng |
| Dữ liệu dùng chung | Chạy lại suite cho kết quả khác nhau | Test sửa cùng một bản ghi, bảng dữ liệu hoặc tệp fixture |
| Trạng thái tiến trình | Chạy riêng thì xanh, chạy cả file thì đỏ | Biến global, singleton, module cache, mock hoặc event listener chưa được khôi phục |
| Thời gian | Lỗi gần nửa đêm, đầu tháng hoặc khi test chạy chậm | Phụ thuộc đồng hồ thật, múi giờ, ngày hiện tại hoặc timer không được kiểm soát |
| Ngẫu nhiên | Chỉ một số lần chạy thất bại | Dữ liệu ngẫu nhiên tạo ra biên, va chạm hoặc chuỗi thao tác chưa được kiểm thử |
| Song song | Chạy tuần tự xanh, chạy nhiều worker thì đỏ | Tranh chấp tài nguyên, tên dữ liệu trùng, ghi đè tệp hoặc cập nhật đồng thời |
| Môi trường | Chỉ lỗi trên một máy hoặc một pipeline | Khác phiên bản runtime, locale, biến môi trường, cấu hình hoặc dịch vụ phụ thuộc |

Không phải mọi test thất bại theo thứ tự đều có lỗi trong assertion. Có thể test trước đã để lại trạng thái làm thay đổi điều kiện đầu vào của test sau. Cũng có thể một test dùng dữ liệu hợp lệ nhưng giả định không có dữ liệu cũ, hoặc một tác vụ nền chưa hoàn tất khi test kế tiếp bắt đầu.

## 2. Phân biệt seed dữ liệu và seed thứ tự

Seed là giá trị khởi tạo cho bộ sinh số giả ngẫu nhiên (PRNG). Với cùng thuật toán, cùng seed và cùng chuỗi lời gọi, PRNG tạo ra cùng chuỗi giá trị. Điều đó giúp tái tạo dữ liệu, lựa chọn nhánh hoặc thứ tự đã được xáo trộn.

Trong kiểm thử, cần phân biệt hai mục đích:

- **Seed dữ liệu:** kiểm soát dữ liệu được tạo ra, chẳng hạn số lượng phần tử, giá trị biên, tên, ngày hoặc tổ hợp thuộc tính.
- **Seed thứ tự:** kiểm soát thứ tự test hoặc thứ tự các thao tác được đưa vào một lần chạy.

Hai mục đích này có liên quan nhưng không nên dùng chung một luồng PRNG. Nếu một test tiêu thụ thêm một số ngẫu nhiên, các test sau có thể nhận dữ liệu khác dù seed gốc không đổi. Nếu cùng một PRNG vừa xáo trộn danh sách test vừa tạo dữ liệu, thay đổi số test hoặc thay đổi thứ tự gọi hàm cũng làm thay đổi dữ liệu. Hãy tách seed cho thứ tự và seed cho từng test.

Seed chỉ kiểm soát những lựa chọn thực sự đi qua PRNG đó. Nó không tự kiểm soát `Date.now()`, `Math.random()` được gọi ở nơi khác, UUID từ hệ điều hành, đồng hồ hệ thống, dữ liệu trên máy chủ, thứ tự phản hồi mạng hay trạng thái cơ sở dữ liệu. Vì vậy, một lần chạy tái lập cần ghi lại cả seed lẫn các điều kiện môi trường quan trọng.

## 3. Chuẩn bị để thay đổi thứ tự một cách có kiểm soát

Trước khi xáo trộn, hãy tạo một baseline ổn định. Chạy suite theo cấu hình hiện tại và lưu commit, lệnh chạy, phiên bản runtime, kết quả từng test, thời gian chạy và cấu hình worker. Nếu suite vốn đã thất bại không ổn định, cần ghi nhận điều đó để không quy nhầm mọi lỗi cho thứ tự mới.

Chọn phạm vi nhỏ trước, sau đó mở rộng:

1. Chạy test nghi vấn riêng lẻ để xác nhận trạng thái độc lập.
2. Chạy các test trong cùng file hoặc cùng nhóm theo thứ tự bình thường.
3. Đảo ngược thứ tự trong nhóm để xem test nào đang dựa vào trạng thái được tạo trước.
4. Xáo trộn thứ tự bằng một seed đã ghi nhận.
5. Chạy lại đúng seed để kiểm tra khả năng tái hiện.
6. Khi đã có kết quả ổn định, mở rộng sang nhiều seed, nhiều worker hoặc nhiều shard.

Không thay đồng thời thứ tự, dữ liệu, worker, browser và môi trường ngay từ đầu. Khi nhiều chiều thay đổi cùng lúc, khó xác định điều kiện nào làm lỗi xuất hiện. Hãy thay một yếu tố, ghi lại kết quả, rồi mới kết hợp các yếu tố có rủi ro tương tác.

### Đảo ngược thứ tự

Đảo ngược thứ tự là phép thử đơn giản: nếu danh sách ban đầu là A, B, C, D thì lần chạy kế tiếp là D, C, B, A. Cách này hữu ích khi nghi ngờ test sau đang dựa vào dữ liệu do test trước tạo ra. Nó không bao phủ mọi hoán vị, nhưng dễ đọc kết quả và dễ thu hẹp cặp test liên quan.

Nếu suite có nhiều file, cần xác định rõ đang đảo thứ tự test bên trong một file hay đảo thứ tự file test. Hai phạm vi này khác nhau. Một số runner chỉ hỗ trợ xáo trộn test trong từng file; thứ tự file có thể được quyết định bởi test sequencer riêng. Hãy kiểm tra khả năng của phiên bản runner đang dùng trước khi diễn giải kết quả.

### Xáo trộn có seed

Xáo trộn ngẫu nhiên giúp thử nhiều thứ tự khác nhau. Điều kiện bắt buộc là seed phải được ghi ra log trước khi chạy test, kể cả khi suite thất bại giữa chừng. Cùng seed chỉ tái tạo cùng thứ tự khi thuật toán xáo trộn, danh sách test đầu vào và phiên bản công cụ cũng không đổi.

Với Jest dùng runner `jest-circus` và phiên bản hỗ trợ các tùy chọn này, có thể dùng:

```bash
npx jest --randomize --seed=41721 --showSeed
```

Để chạy lại một file gây lỗi với cùng seed:

```bash
npx jest path/to/failing.test.ts --randomize --seed=41721 --showSeed
```

Trong Jest, `--randomize` xáo trộn thứ tự các test trong một file. Nó không đồng nghĩa với việc xáo trộn toàn bộ thứ tự file test. Tùy chọn này phụ thuộc runner `jest-circus`; hãy kiểm tra `npx jest --help` và phiên bản Jest của dự án trước khi đưa lệnh vào CI. Ghi cả phiên bản Jest và runner vì thuật toán hoặc phạm vi sắp xếp có thể thay đổi theo cấu hình.

## 4. Tạo seed độc lập cho từng test

Khi test tạo dữ liệu ngẫu nhiên, nên tạo seed riêng từ seed gốc và định danh ổn định của test. Nhờ vậy, test có thể nhận cùng dữ liệu khi thứ tự suite thay đổi. Định danh phải ổn định, ví dụ `user-can-edit-profile`, không nên dùng số thứ tự hiện tại trong danh sách.

Ví dụ dưới đây minh họa một bộ sinh số và phép xáo trộn có seed trong một harness JavaScript nhỏ. Trong dự án thực tế, ưu tiên chức năng randomization đã được runner hoặc thư viện property-based testing hỗ trợ; nếu tự viết, hãy giữ thuật toán này ổn định và ghi phiên bản của nó vào metadata lần chạy.

```ts
type TestCase = {
  id: string;
  run: (context: { random: () => number }) => Promise<void>;
};

function createRandom(seed: number): () => number {
  let state = seed >>> 0;
  if (state === 0) state = 0x9e3779b9;

  return () => {
    state ^= state << 13;
    state ^= state >>> 17;
    state ^= state << 5;
    return (state >>> 0) / 0x1_0000_0000;
  };
}

function deriveSeed(baseSeed: number, testId: string): number {
  let hash = 2166136261;
  const input = `${baseSeed}:${testId}`;
  for (let i = 0; i < input.length; i++) {
    hash ^= input.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  return hash >>> 0;
}

function shuffle<T>(items: T[], seed: number): T[] {
  const result = [...items];
  const random = createRandom(seed);
  for (let i = result.length - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1));
    [result[i], result[j]] = [result[j], result[i]];
  }
  return result;
}

async function runSuite(testCases: TestCase[]): Promise<void> {
  const baseSeed = Number(process.env.TEST_SEED ?? '41721');
  if (!Number.isInteger(baseSeed) || baseSeed < 0 || baseSeed > 0xffffffff) {
    throw new Error('TEST_SEED must be an unsigned 32-bit integer');
  }

  console.log(`ORDER_SEED=${baseSeed}`);
  const ordered = shuffle(testCases, baseSeed);

  for (const testCase of ordered) {
    const testSeed = deriveSeed(baseSeed, testCase.id);
    console.log(`TEST_ID=${testCase.id} TEST_SEED=${testSeed}`);
    await testCase.run({ random: createRandom(testSeed) });
  }
}
```

Đoạn mã là ví dụ về nguyên tắc, không phải một test runner hoàn chỉnh. Nó chạy tuần tự để thể hiện rõ thứ tự. Khi chạy song song, runner phải truyền seed theo test ID và lưu worker hoặc shard tương ứng. Không dùng chung một đối tượng PRNG mutable cho nhiều worker vì lịch thực thi có thể làm thay đổi thứ tự tiêu thụ giá trị.

Việc tạo seed theo test ID giúp dữ liệu của test ít bị ảnh hưởng bởi việc thêm hoặc xóa test khác. Tuy nhiên, nó không tự cô lập cơ sở dữ liệu, filesystem, cache hay dịch vụ ngoài. Mỗi test vẫn phải tự chuẩn bị và dọn trạng thái mà nó sở hữu.

## 5. Những nguồn ngẫu nhiên và thời gian cần kiểm soát

Khi một lỗi chỉ xuất hiện với một seed, hãy xác định nguồn biến thiên nào được seed điều khiển. Những nguồn phổ biến gồm:

- Dữ liệu sinh ngẫu nhiên: số lượng phần tử, giá trị biên, chuỗi, ngày, trạng thái và quan hệ giữa các bản ghi.
- Thứ tự: test, bước trong workflow, sự kiện, message hoặc tác vụ được đưa vào hàng đợi.
- Thời gian: ngày hiện tại, múi giờ, DST, timeout, timer và lịch chạy tác vụ nền.
- Định danh: UUID, tên tệp, tên tài khoản, số thứ tự hoặc khóa dùng chung.
- Lịch thực thi: worker, shard, concurrency, thứ tự hoàn tất của promise và phản hồi mạng.
- Môi trường: locale, timezone, encoding, biến môi trường, phiên bản runtime và cấu hình dịch vụ.

Đối với thời gian, dùng clock giả hoặc đồng hồ có thể điều khiển trong test. Đối với dữ liệu ngẫu nhiên, truyền PRNG vào hàm tạo dữ liệu thay vì gọi `Math.random()` rải rác trong mã nghiệp vụ và test. Đối với ID, tạo namespace duy nhất theo run ID và test ID. Đối với tác vụ bất đồng bộ, chờ điều kiện hoặc sự kiện cụ thể thay vì dựa vào `sleep` cố định.

Không cố định mọi thứ một cách máy móc. Nếu sản phẩm phải xử lý thời gian thực, tính ngẫu nhiên hoặc xử lý đồng thời, test vẫn cần kiểm tra các hành vi đó. Điều cần kiểm soát là cách tạo điều kiện kiểm thử và cách lưu lại điều kiện khi thất bại, để nhóm có thể lặp lại một tình huống cụ thể.

## 6. Tìm test gây nhiễu khi phát hiện lỗi theo thứ tự

Giả sử test `save-profile` thất bại sau khi xáo trộn, nhưng chạy riêng thì xanh. Hãy điều tra theo từng bước:

1. Chạy lại đúng commit, seed, lệnh, phiên bản runner và cấu hình worker đã gây lỗi.
2. Chạy `save-profile` riêng với cùng dữ liệu và cùng seed dữ liệu. Nếu vẫn lỗi, tập trung vào chính test hoặc môi trường.
3. Chạy nhóm test ở thứ tự ban đầu, rồi đảo thứ tự. Ghi lại test ngay trước khi lỗi xuất hiện.
4. Chia nhỏ danh sách tiền tố hoặc nhóm test để tìm test có khả năng tạo ra trạng thái gây nhiễu.
5. Chạy test nghi vấn theo cặp: test chuẩn bị trạng thái và test thất bại. Sau đó chạy từng test với fixture sạch.
6. Kiểm tra dữ liệu dùng chung, biến global, mock, fake timer, listener, cache, tệp tạm và tác vụ nền.
7. Sau khi sửa, chạy lại seed gây lỗi, test riêng lẻ, thứ tự bình thường và một số thứ tự khác.

Ví dụ: `create-admin` tạo một người dùng có email cố định nhưng không xóa sau test. `edit-user` tìm người dùng theo email đó và giả định chỉ có một bản ghi. Khi `edit-user` chạy trước, nó không tìm thấy dữ liệu; khi chạy sau, nó có thể cập nhật nhầm bản ghi cũ. Cách sửa là để `edit-user` tự tạo fixture với ID riêng, rồi xóa fixture trong bước teardown, không dựa vào test `create-admin`.

Nếu lỗi biến mất khi chạy riêng, đừng kết luận rằng test “không tái hiện”. Điều đó là bằng chứng về một dependency có thể nằm ở thứ tự, trạng thái dùng chung hoặc lịch thực thi. Cần giữ lại thứ tự thất bại và thu hẹp nhóm test trước khi sửa.

## 7. Sửa dependency ẩn tại nguồn

Các cách sửa thường gặp gồm:

- **Tạo fixture riêng:** mỗi test tạo bản ghi và định danh riêng, không phụ thuộc dữ liệu do test khác tạo.
- **Dọn dẹp chắc chắn:** dùng `try/finally`, hook teardown hoặc transaction rollback để dọn kể cả khi assertion thất bại.
- **Khôi phục trạng thái global:** trả lại mock, timer, environment variable, listener, module state và cấu hình sau test.
- **Cô lập tài nguyên:** cấp schema, namespace, thư mục tạm hoặc tài khoản riêng theo test hoặc test run.
- **Điều khiển clock:** dùng clock giả cho logic thời gian và kiểm tra rõ timezone khi cần.
- **Chờ theo điều kiện:** chờ request, event hoặc trạng thái hoàn tất; tránh sleep tùy ý.
- **Tách luồng PRNG:** seed theo test ID, không để test khác tiêu thụ mất các giá trị ngẫu nhiên mà test hiện tại cần.
- **Kiểm soát tác vụ nền:** chờ job kết thúc, xóa queue thử nghiệm hoặc cô lập queue theo run ID.

Không nên sửa lỗi bằng cách ép một thứ tự cố định nếu thứ tự đó không phải một ràng buộc nghiệp vụ thật. Việc sắp xếp test để che dependency chỉ làm lỗi quay lại khi runner thay đổi, khi test mới được thêm hoặc khi chạy song song. Nếu thứ tự là một phần hợp lệ của kịch bản tích hợp, hãy biểu diễn nó trong cùng một test workflow và quản lý trạng thái của workflow đó một cách tường minh.

## 8. Đưa thử nghiệm seed và thứ tự vào CI/CD

Một chiến lược thực tế nên cân bằng giữa tốc độ phản hồi và khả năng phát hiện lỗi:

| Giai đoạn | Cách chạy gợi ý | Mục tiêu |
|---|---|---|
| Pull request | Một seed ổn định, suite smoke hoặc P0 | Phát hiện hồi quy nhanh và giữ kết quả dễ so sánh |
| Sau hợp nhất | Một số seed đã chọn, bao gồm seed gần đây từng phát hiện lỗi | Mở rộng độ phủ mà vẫn kiểm soát thời gian |
| Chạy ban đêm | Nhiều seed luân phiên, thêm thứ tự đảo ngược hoặc xáo trộn | Tìm dependency ít xuất hiện trong lượt chạy thông thường |
| Trước phát hành | Seed gây lỗi đã biết, suite hồi quy liên quan và cấu hình production-like | Xác minh lỗi đã được sửa trong điều kiện gần thực tế |

Số lượng seed và tần suất chạy cần dựa trên thời gian pipeline, mức độ rủi ro và lịch sử lỗi. Không cần chạy hàng trăm seed ở mọi pull request. Quan trọng là có một lịch chạy mở rộng, seed có thể truy vết và cơ chế đưa seed từng gây lỗi trở lại bộ kiểm tra hồi quy.

Khi test thất bại, pipeline nên:

1. Ghi seed thứ tự, seed dữ liệu, commit, lệnh chạy và phiên bản công cụ ngay từ đầu.
2. Lưu danh sách test theo đúng thứ tự thực tế, kể cả test chưa kịp chạy.
3. Giữ log, trace, screenshot, report và dữ liệu đầu vào cần thiết để tái hiện.
4. Retry bằng chính seed và cấu hình ban đầu để xác nhận lỗi, không tự đổi seed trước lần tái hiện.
5. Nếu retry xanh, đánh dấu lần chạy đầu là flaky hoặc không ổn định và mở luồng điều tra; không xóa dấu vết thất bại.
6. Khi đã tìm ra seed gây lỗi, thêm nó vào danh sách hồi quy có kiểm soát và ghi lý do.

Nếu chạy phân tán, lưu shard, worker ID, số worker và cách phân chia test. Cùng một seed nhưng danh sách test khác nhau hoặc cách chia shard khác nhau có thể tạo ra lịch thực thi khác. Khi cần tái hiện một lỗi tranh chấp, có thể phải giữ cả concurrency và worker count như lần thất bại.

## 9. Ghi nhận đủ thông tin để tái hiện

Seed đơn lẻ không đủ để tái hiện. Báo cáo nên có các trường sau:

| Trường | Ví dụ hoặc nội dung |
|---|---|
| Mã build / commit | SHA hoặc phiên bản artifact |
| Lệnh chạy | Toàn bộ command và filter test |
| Runner và phiên bản | Jest, Vitest, Playwright hoặc công cụ đang dùng |
| Seed thứ tự | Giá trị seed và thuật toán xáo trộn nếu tự triển khai |
| Seed dữ liệu | Seed gốc và seed được suy ra cho test thất bại |
| Thứ tự thực tế | Danh sách test hoặc file theo thứ tự đã chạy |
| Lịch thực thi | Worker, shard, concurrency, retry và timeout |
| Runtime | Phiên bản Node.js hoặc runtime, hệ điều hành, container image |
| Môi trường | Biến cấu hình cần thiết, locale, timezone, feature flag |
| Dữ liệu | Fixture, ID namespace, trạng thái ban đầu hoặc cách tạo lại |
| Kết quả | Test thất bại đầu tiên, lỗi, tần suất và kết quả retry |
| Bằng chứng | Log, report, trace, screenshot và mã tương quan |

Mẫu ghi nhận có thể đưa vào ticket:

```text
Tiêu đề:
Mã build / commit:
Lệnh chạy và filter:
Runner / phiên bản:
Runtime / hệ điều hành / container image:
ORDER_SEED:
DATA_SEED:
Thuật toán randomization / phiên bản:
Thứ tự test thực tế:
Worker / shard / concurrency:
Locale / timezone / feature flag:
Dữ liệu ban đầu / fixture / namespace:

Test thất bại đầu tiên:
Test chạy ngay trước đó:
Kết quả khi chạy riêng:
Kết quả khi đảo thứ tự:
Kết quả khi chạy lại cùng seed:
Kết quả với seed khác:
Log / report / trace:
Các bước tái hiện:
Nguyên nhân đã xác nhận hoặc giả thuyết:
```

Không ghi token, mật khẩu, cookie xác thực hoặc dữ liệu cá nhân vào artifact CI. Nếu cần lưu snapshot dữ liệu, hãy dùng dữ liệu giả lập hoặc bản đã làm sạch và áp dụng quyền truy cập phù hợp. Seed thường không phải bí mật, nhưng dữ liệu được tạo ra từ seed có thể chứa thông tin không phù hợp để chia sẻ nếu test dùng dữ liệu thật.

## 10. Những sai lầm cần tránh

- Chỉ đổi seed sau khi lỗi xảy ra mà không lưu seed của lần thất bại đầu tiên.
- Retry bằng seed mới rồi coi lần chạy xanh là bằng chứng lỗi đã hết.
- Dùng chung một PRNG mutable cho toàn suite khiến dữ liệu phụ thuộc thứ tự tiêu thụ.
- Dùng số thứ tự test làm định danh để suy ra seed; thêm một test mới sẽ làm thay đổi seed của các test khác.
- Xáo trộn test nhưng không lưu danh sách thứ tự thực tế.
- Thay đổi đồng thời seed, worker, browser và dữ liệu khiến nguyên nhân khó xác định.
- Dùng `sleep` dài để tránh race condition mà không xác định điều kiện đồng bộ thật.
- Bỏ qua hoặc quarantine test flaky vô thời hạn mà không có người phụ trách và hạn xử lý.
- Sắp xếp test cố định để che trạng thái rò rỉ giữa các test.

Randomization là công cụ phát hiện vấn đề. Nó không thay thế việc thiết kế test độc lập, dữ liệu cô lập và cleanup đáng tin cậy.

## 11. Checklist vận hành

- [ ] Có baseline và lệnh chạy chuẩn trước khi bật randomization.
- [ ] Seed thứ tự và seed dữ liệu được tách biệt, ghi log ngay khi bắt đầu.
- [ ] Mỗi test có định danh ổn định và dữ liệu riêng.
- [ ] Có thể chạy lại đúng seed, đúng phiên bản runner và đúng cấu hình.
- [ ] Đã thử thứ tự đảo ngược và xáo trộn trên phạm vi phù hợp.
- [ ] Khi lỗi, lưu danh sách test theo thứ tự thực tế và test chạy ngay trước lỗi.
- [ ] Đã thử chạy riêng và thu hẹp nhóm test gây nhiễu.
- [ ] Dữ liệu, timer, mock, listener và tài nguyên dùng chung được dọn dẹp.
- [ ] Retry giữ nguyên seed để xác nhận; kết quả retry không xóa lần thất bại đầu.
- [ ] Seed từng gây lỗi được đưa vào hồi quy với lý do rõ ràng.
- [ ] Pipeline lưu worker, shard, concurrency và bằng chứng cần thiết.

Khi nhóm thường xuyên đổi seed và thứ tự chạy trong một chiến dịch có kiểm soát, dependency ẩn sẽ xuất hiện sớm hơn trong quá trình phát triển. Việc lưu seed, thứ tự thực tế và cấu hình môi trường giúp tái hiện lỗi thay vì phỏng đoán. Sau khi sửa tại nguồn, test có thể chạy độc lập, theo thứ tự khác nhau và trên nhiều worker với kết quả ổn định hơn.
