# Kiểm chứng bản sửa qua nhiều seed, thứ tự và mức song song

Một test flaky có thể pass sau khi sửa một lần nhưng vẫn thất bại ở seed khác, khi test được sắp xếp theo thứ tự khác hoặc khi nhiều worker chạy đồng thời. Chỉ chạy lại đúng một lệnh đã từng fail chưa đủ chứng minh nguyên nhân đã được loại bỏ. Bản sửa cần được kiểm chứng trong nhiều điều kiện đại diện, đồng thời giữ lại thông tin để tái hiện chính xác bất kỳ lần thất bại nào.

Chiến dịch xác minh nên thay đổi có kiểm soát ba yếu tố: seed dùng để tạo dữ liệu, seed hoặc quy tắc dùng để sắp xếp test, và mức song song. Cần tách các yếu tố này để biết bản sửa xử lý đúng nguồn bất ổn nào. Nếu thay dữ liệu, thứ tự, số worker, browser và môi trường cùng lúc, kết quả pass không cho biết yếu tố nào đã thay đổi kết quả.

## 1. Mục tiêu của chiến dịch xác minh

Sau khi sửa flaky test, nhóm cần chứng minh:

- Điều kiện từng làm test thất bại đã được tái hiện và kiểm tra lại.
- Test pass với seed dữ liệu từng gây lỗi và các seed bổ sung có chủ đích.
- Test không phụ thuộc vào một thứ tự quen thuộc; các thứ tự đại diện đều cho kết quả ổn định.
- Test hoạt động ở mức song song dự kiến dùng trong CI, đồng thời không tranh chấp tài nguyên hoặc dữ liệu.
- Test không chỉ pass nhờ retry; kết quả của attempt đầu tiên vẫn được ghi nhận.
- Mọi lần chạy đều có thể truy vết qua commit, build, seed, thứ tự, worker, môi trường và artifact.

Không cần thử mọi tổ hợp có thể có. Hãy bắt đầu từ điều kiện lỗi đã biết, sau đó mở rộng từng chiều theo rủi ro và chi phí. Với lỗi nghiêm trọng hoặc test bảo vệ luồng nghiệp vụ quan trọng, phạm vi thử nghiệm cần rộng hơn test ít rủi ro.

## 2. Ba chiều cần kiểm soát độc lập

| Chiều | Giá trị cần lưu | Câu hỏi cần trả lời |
|---|---|---|
| Seed dữ liệu (`data_seed`) | Seed, phiên bản generator, test ID và dữ liệu fixture | Dữ liệu khác nhau có làm lộ lỗi hoặc thay đổi kết quả không? |
| Seed thứ tự (`order_seed`) | Seed, thuật toán shuffle, danh sách test thực tế | Test có phụ thuộc vào test chạy trước hay không? |
| Mức song song (`workers`) | Số worker, shard, job đồng thời và worker thực tế | Lỗi có xuất hiện do race, shared state hoặc quá tải không? |

Ba chiều này phải có ý nghĩa riêng. `data_seed` điều khiển dữ liệu giả lập hoặc fixture được tạo; `order_seed` điều khiển thứ tự test; `workers` điều khiển mức thực thi đồng thời. Một runner có thể dùng chung nguồn random nội bộ cho nhiều chức năng, nhưng chiến dịch kiểm chứng nên tách nguồn seed ở lớp test để một thay đổi trong thứ tự không làm dữ liệu của từng test thay đổi ngoài dự kiến.

Ngoài ba chiều chính, hãy cố định hoặc ghi nhận commit, browser, runtime, OS/container image, locale, timezone, feature flag, môi trường, timeout và dependency. Nếu một giá trị cần thay đổi để kiểm tra riêng một giả thuyết, hãy coi đó là một chiều thử nghiệm bổ sung và thay đổi có chủ đích.

## 3. Đóng băng baseline trước khi kiểm chứng

Trước khi chạy chiến dịch, lưu lại trạng thái lỗi và điều kiện của lần chạy gốc. Nếu có thể, chạy cả phiên bản trước sửa và sau sửa trên cùng môi trường để xác nhận phép thử thật sự có khả năng phát hiện lỗi.

Thông tin baseline cần lưu:

- Defect ID, test ID, run ID và test execution ID.
- Commit SHA của bản trước sửa và bản đã sửa.
- Build ID hoặc artifact digest.
- Seed dữ liệu và seed thứ tự của lần lỗi gốc.
- Danh sách test và thứ tự thực tế đã chạy.
- Số worker, shard, job đồng thời và worker chứa test lỗi.
- Browser/runtime/OS, locale, timezone và cấu hình.
- Fixture, trạng thái dữ liệu ban đầu và ID tài nguyên dùng chung.
- Log, trace, screenshot, request/correlation ID và report.

Không ghi đè artifact của lần thất bại ban đầu bằng artifact của lần chạy lại. Giữ riêng baseline trước sửa, lần xác minh sau sửa và các attempt retry để so sánh.

## 4. Chọn seed dữ liệu có chủ đích

Seed dữ liệu giúp tạo lại một tập fixture giả lập. Seed được lưu cho phép tạo lại dữ liệu trong cùng generator và cùng phiên bản. Tuy nhiên, một seed chỉ tái lập được khi thuật toán, thứ tự gọi random, phiên bản thư viện và các đầu vào liên quan không đổi.

### Tập seed nên bao gồm

1. **Seed từng gây lỗi:** luôn chạy lại seed từ defect để kiểm tra đúng điều kiện ban đầu.
2. **Seed baseline:** một seed ổn định được dùng trong CI thường ngày để so sánh giữa các build.
3. **Seed biên:** tạo dữ liệu rỗng, số lượng tối thiểu/tối đa, chuỗi Unicode, giá trị sát giới hạn, ngày cuối tháng hoặc trạng thái đặc biệt.
4. **Seed mới:** chọn một tập seed chưa dùng để tìm các tổ hợp dữ liệu khác.
5. **Seed tái lập từ CI:** giữ nguyên seed của các lần thất bại mới để có thể điều tra sau đó.

Không nên chỉ dùng seed “đẹp” tạo dữ liệu đơn giản. Nếu test xử lý danh sách, hãy có seed tạo danh sách rỗng, một phần tử, nhiều phần tử và dữ liệu trùng. Nếu test xử lý thời gian, tạo ngày ở ranh giới tháng/năm và múi giờ khác nhau theo đúng phạm vi yêu cầu.

### Tách random stream theo test ID

Nếu tất cả test dùng một `Math.random()` toàn cục, thêm một test mới hoặc đổi thứ tự gọi generator có thể làm dữ liệu của các test khác thay đổi. Điều này khiến việc so sánh seed khó hơn.

Một cách tốt hơn là tạo random stream riêng theo `data_seed` và `test_id`:

```ts
function hashString(value: string): number {
  let hash = 2166136261;
  for (let i = 0; i < value.length; i += 1) {
    hash ^= value.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  return hash >>> 0;
}

function mulberry32(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state += 0x6D2B79F5;
    let value = state;
    value = Math.imul(value ^ (value >>> 15), value | 1);
    value ^= value + Math.imul(value ^ (value >>> 7), value | 61);
    return ((value ^ (value >>> 14)) >>> 0) / 4294967296;
  };
}

function randomForTest(dataSeed: string, testId: string): () => number {
  return mulberry32(hashString(`${dataSeed}:${testId}`));
}

const random = randomForTest(process.env.DATA_SEED ?? 'baseline', 'profile.create');
const displayName = `User-${Math.floor(random() * 1_000_000)}`;
```

Đây là PRNG minh họa cho dữ liệu test, không dùng cho mật mã hoặc bảo mật. Với cùng `data_seed`, `test_id` và thuật toán, stream của test được giữ ổn định ngay cả khi thứ tự test thay đổi. Nếu cần thay thuật toán hoặc cách tạo fixture, ghi phiên bản generator để biết seed cũ có còn tái lập được không.

Không dùng seed làm ID duy nhất cho tài nguyên dùng chung. Hãy kết hợp run ID, test execution ID hoặc UUID để tránh va chạm giữa các job chạy đồng thời. Seed điều khiển nội dung giả lập; namespace điều khiển quyền sở hữu tài nguyên.

## 5. Kiểm chứng nhiều thứ tự thực thi

Mục tiêu của việc thay đổi thứ tự là phát hiện test ngầm dựa vào dữ liệu hoặc trạng thái do test khác để lại. Một tập thứ tự đại diện có thể gồm:

- Thứ tự mặc định của runner.
- Thứ tự đảo ngược.
- Một số thứ tự ngẫu nhiên với seed đã ghi.
- Thứ tự đặt test nghi vấn ngay trước và ngay sau test từng gây nhiễu.
- Thứ tự trong đó test chạy đầu tiên trên worker sạch.
- Thứ tự của các shard hoặc project mà CI thực tế sử dụng.

Khi phát hiện lỗi theo một thứ tự cụ thể, lưu danh sách test thực tế, không chỉ lưu seed. Nếu phiên bản runner hoặc thuật toán shuffle thay đổi, cùng seed có thể tạo ra thứ tự khác.

### Jest: randomize trong file

Jest cung cấp `--randomize` để xáo trộn thứ tự test trong một file, `--seed` để đặt seed cho randomization và `--showSeed` để hiển thị seed đã dùng. Có thể kết hợp với `--maxWorkers` để điều chỉnh mức song song:

```bash
npx jest --randomize --seed=18427 --showSeed --maxWorkers=2
```

Lưu ý: `--randomize` của Jest xáo trộn thứ tự test trong từng file; nó không đồng nghĩa với việc xáo trộn thứ tự tất cả file test trên toàn repository. Nếu cần kiểm chứng thứ tự giữa các file, phải dùng test sequencer phù hợp hoặc cơ chế lập lịch riêng, đồng thời ghi danh sách file và thứ tự thực tế. Cú pháp và khả năng của runner cần được xác nhận theo phiên bản đang dùng.

Với runner không có randomization tích hợp, có thể tạo test sequencer hoặc wrapper nhận `order_seed`, sinh một danh sách thứ tự rõ ràng và truyền danh sách đó cho runner. Không dựa vào thứ tự liệt kê của filesystem vì thứ tự đó có thể thay đổi giữa OS hoặc môi trường.

## 6. Kiểm chứng ở nhiều mức song song

Chạy tuần tự giúp tách dependency thứ tự khỏi race condition. Chạy song song giúp phát hiện shared state, thao tác không nguyên tử và tranh chấp tài nguyên. Nên thử từ mức thấp lên cao:

| Mức | Cấu hình tham khảo | Mục tiêu |
|---|---|---|
| Tuần tự | 1 worker hoặc chế độ in-band | Xác nhận test ổn định khi không có cạnh tranh đồng thời |
| Song song thấp | 2 worker | Phát hiện tranh chấp cơ bản giữa hai test |
| Song song trung bình | 4 worker hoặc mức CI phổ biến | Kiểm tra cấu hình thường dùng trong pipeline |
| Tải cao có kiểm soát | Mức concurrency tối đa được hỗ trợ | Tìm giới hạn capacity, connection, CPU và RAM |

Chọn các mức theo năng lực runner và dịch vụ phụ thuộc. Không tăng worker vượt giới hạn chỉ để “stress” nếu môi trường không được thiết kế cho tải đó; khi cần kiểm thử tải, dùng môi trường và kế hoạch riêng. Ghi cả số worker cấu hình lẫn số worker thực tế, số job/shard và mức tải của backend.

Nếu lỗi chỉ xuất hiện khi chạy song song, kiểm tra namespace dữ liệu, database connection, queue, port, file, browser context, global state và cleanup. Nếu test pass tuần tự nhưng fail ở 2 worker, chưa đủ kết luận lỗi nằm trong sản phẩm; cần xác định tài nguyên nào bị chia sẻ và thao tác nào cạnh tranh.

## 7. Thiết kế ma trận thử nghiệm

Một ma trận đầy đủ có thể tạo ra rất nhiều lần chạy. Ví dụ 5 seed dữ liệu × 5 seed thứ tự × 4 mức worker = 100 lượt chạy. Nếu mỗi lượt mất 15 phút, chi phí đã đáng kể trước khi tính browser matrix và retry. Vì vậy, hãy dùng chiến lược nhiều giai đoạn.

### Giai đoạn A: tái hiện chính xác

- Dùng seed dữ liệu và seed thứ tự từ defect.
- Dùng đúng commit, build, môi trường và mức worker từng gây lỗi.
- Chạy phiên bản trước sửa để xác nhận điều kiện vẫn tái hiện nếu còn có thể.
- Chạy bản sửa với cùng điều kiện và lưu đầy đủ kết quả.

### Giai đoạn B: kiểm tra từng chiều

- Giữ nguyên thứ tự và worker, thay `data_seed`.
- Giữ nguyên dữ liệu và worker, thay `order_seed`.
- Giữ nguyên dữ liệu và thứ tự, thay mức `workers`.
- So sánh kết quả để xác định chiều nào còn làm test biến động.

### Giai đoạn C: kiểm tra tương tác

Sau khi từng chiều riêng lẻ ổn định, chọn một số tổ hợp đại diện. Ví dụ, kết hợp seed dữ liệu biên với thứ tự ngẫu nhiên và 2–4 worker để tìm lỗi chỉ xuất hiện khi nhiều yếu tố cùng xảy ra. Ưu tiên tổ hợp liên quan giả thuyết nguyên nhân và môi trường thực tế.

### Giai đoạn D: xác nhận trên CI

Chạy chiến dịch trên runner, container, browser và dependency gần với pipeline thật. Lưu kết quả của từng tổ hợp, kể cả lần pass, để so sánh thời gian và tài nguyên. Sau đó đưa một tập nhỏ seed/worker đại diện vào nightly hoặc lịch kiểm tra định kỳ.

## 8. Ví dụ ma trận GitHub Actions với Jest

Ví dụ sau minh họa cách đưa seed dữ liệu, seed thứ tự và số worker thành các chiều ma trận độc lập. Lệnh giả định test suite có đọc `DATA_SEED` để tạo fixture theo quy ước đã thiết kế.

```yaml
name: Flaky fix verification

on:
  workflow_dispatch:
  pull_request:

jobs:
  verify:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    strategy:
      fail-fast: false
      max-parallel: 4
      matrix:
        data_seed: ["baseline-1", "failure-1842", "boundary-unicode"]
        order_seed: [18427, 39201, 77103]
        workers: [1, 2, 4]

    env:
      DATA_SEED: ${{ matrix.data_seed }}

    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: 22
          cache: npm
      - run: npm ci
      - name: Run seeded tests
        run: >-
          npx jest --randomize
          --seed=${{ matrix.order_seed }}
          --showSeed
          --maxWorkers=${{ matrix.workers }}
      - name: Upload evidence
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: flaky-${{ matrix.data_seed }}-${{ matrix.order_seed }}-w${{ matrix.workers }}
          path: |
            test-results/
            artifacts/
          if-no-files-found: warn
          retention-days: 14
```

Ma trận trên tạo 27 tổ hợp. `max-parallel: 4` giới hạn số job chạy cùng lúc để tránh làm quá tải runner hoặc backend. `workers: 1` chạy một worker; nếu cần thực thi trong cùng process, có thể tạo một job tuần tự riêng dùng `--runInBand` và bỏ `--maxWorkers`. Không truyền đồng thời hai chế độ nếu runner coi chúng là lựa chọn loại trừ.

Ví dụ dùng Jest randomization trong từng file; nếu mục tiêu là đổi thứ tự giữa file, cần bổ sung sequencer hoặc chia nhóm file có chủ đích. Lệnh test cũng phải ghi `run_id`, `data_seed`, `order_seed`, worker, commit và danh sách test thực tế vào metadata. Tên artifact cần duy nhất cho từng tổ hợp để không ghi đè bằng chứng.

Trong repository có dữ liệu test tốn kém hoặc môi trường chia sẻ, không nên bật cả ma trận lớn trên mọi pull request. Có thể chạy một tập nhỏ khi review PR, rồi chạy ma trận rộng hơn vào nightly hoặc trước release.

## 9. Đọc kết quả và xác định nguồn biến động còn lại

Kết quả của chiến dịch nên được tổng hợp theo seed dữ liệu, seed thứ tự, mức song song và môi trường. Không chỉ nhìn trạng thái xanh/đỏ tổng thể.

| Mẫu kết quả | Diễn giải cần kiểm tra |
|---|---|
| Fail với mọi seed, mọi thứ tự và mọi mức worker | Có thể bản sửa chưa xử lý defect hoặc assertion/fixture sai ổn định |
| Chỉ fail với seed dữ liệu cụ thể | Dữ liệu biên, generator, fixture hoặc giả định về input còn vấn đề |
| Chỉ fail với một order seed hoặc thứ tự cụ thể | Dependency thứ tự, setup hoặc cleanup chưa được loại bỏ |
| Tuần tự pass, song song fail | Shared state, race condition, tài nguyên hoặc capacity |
| Chỉ fail ở mức worker cao | Giới hạn CPU/RAM, connection pool, queue hoặc backend overload |
| Chỉ fail trên một browser/OS | Khác biệt môi trường, engine, font, locale hoặc driver |
| Attempt đầu fail, retry pass | Test vẫn có dấu hiệu flaky; cần giữ artifact và điều tra nguyên nhân |
| Không có test nào thực sự chạy nhưng job xanh | Lỗi cấu hình pipeline hoặc bộ lọc; không phải bằng chứng bản sửa đúng |

Một seed đơn lẻ không xác định được nguyên nhân. Nếu chỉ một seed fail, hãy tái tạo fixture từ seed đó, so sánh dữ liệu cụ thể với seed pass và xác định trường nào làm thay đổi nhánh xử lý. Nếu chỉ một thứ tự fail, so sánh test đứng trước nó và trạng thái tài nguyên sau cleanup.

## 10. Đặt tiêu chí chấp nhận trước khi chạy

Tiêu chí nên được quyết định trước chiến dịch để tránh thay đổi cách đánh giá sau khi nhìn thấy kết quả. Ví dụ:

- Seed từng gây lỗi phải pass trên build có bản sửa.
- Tập seed dữ liệu đã chọn phải pass trong các thứ tự và mức worker thuộc phạm vi hỗ trợ.
- Không có test nào pass chỉ nhờ retry trong chiến dịch xác minh trọng yếu; nếu retry được bật, phải báo cáo từng attempt.
- Không có test bị bỏ qua hoặc blocked ngoài kế hoạch mà không có quyết định chấp nhận rõ ràng.
- Không xuất hiện lỗi cleanup, rò rỉ tài nguyên hoặc dữ liệu trùng giữa các lần chạy.
- Thời gian và mức tiêu thụ tài nguyên nằm trong giới hạn CI đã thống nhất.
- Log và artifact đủ để tái hiện mọi lần fail.

Không nên đặt một con số seed cố định cho mọi defect. Test đơn giản có thể cần một tập nhỏ nhưng có seed lỗi và dữ liệu biên; lỗi concurrency khó tái hiện có thể cần nhiều lượt chạy và mức tải cao hơn. Ghi lý do chọn số lần chạy, phạm vi seed và giới hạn của kết luận.

### Diễn giải số lần chạy không có lỗi

Nếu chạy (n) lần độc lập và không quan sát thấy failure, có thể dùng quy tắc gần đúng `3/n` làm giới hạn trên 95% cho xác suất lỗi trong điều kiện thử nghiệm tương tự. Ví dụ, 30 lần không lỗi tương ứng giới hạn xấp xỉ 10%; 100 lần không lỗi tương ứng xấp xỉ 3%.

Đây chỉ là ước lượng thống kê theo giả định các lần thử độc lập và cùng phân bố. Các seed có thể không độc lập, nhiều lần chạy trên cùng runner có thể chia sẻ trạng thái, và lỗi hiếm có thể cần điều kiện chưa được đưa vào ma trận. Vì vậy, không được diễn giải “100 lần pass” thành “đã chứng minh không còn flaky”. Hãy kết hợp thử nghiệm có mục tiêu, độ phủ điều kiện và theo dõi dài hạn trong CI.

## 11. Lưu bằng chứng để tái lập

Mỗi tổ hợp thử nghiệm cần có metadata riêng. Tối thiểu lưu:

- `run_id`, defect ID, test ID và test execution ID.
- Commit SHA, build ID, artifact/image digest.
- `data_seed`, `order_seed`, phiên bản generator và thuật toán shuffle.
- Danh sách test thực tế theo thứ tự chạy.
- Worker count, shard, job concurrency và worker ID.
- Browser/runtime/OS, locale, timezone và cấu hình liên quan.
- Trạng thái từng attempt, duration, timeout và retry.
- Log, JUnit/JSON report, trace, screenshot, video và request/correlation ID.
- Trạng thái dữ liệu ban đầu và ID namespace của fixture.

Với một lần fail, ghi chính xác lệnh hoặc cấu hình dùng để chạy lại. Nếu test runner chỉ hiển thị seed mà không xuất danh sách thứ tự, hãy bổ sung reporter hoặc test sequencer ghi danh sách đó. Không lưu secret, cookie, token hoặc dữ liệu cá nhân không cần thiết trong artifact.

## 12. Chạy chiến dịch trên CI mà không tạo tải không kiểm soát

Ma trận seed và worker có thể nhân số job nhanh chóng. Trước khi mở rộng, ước tính tổng lượt chạy, thời gian, số runner và tải lên dịch vụ dùng chung.

- Giới hạn `max-parallel` ở cấp matrix.
- Dùng runner pool phù hợp với loại test; browser test cần RAM và CPU khác unit test.
- Tạo namespace dữ liệu theo run và tổ hợp seed để các job không ghi đè nhau.
- Giới hạn database connection, queue consumer và API rate theo capacity.
- Không chạy đồng thời nhiều chiến dịch trên cùng staging nếu chúng dùng chung tài khoản hoặc dữ liệu có thể thay đổi.
- Đặt timeout cho mỗi job và giữ ngân sách upload artifact.
- Dừng sớm một chiến dịch nếu môi trường prerequisite không sẵn sàng; đánh dấu blocked thay vì tạo hàng loạt failure nhiễu.
- Tách smoke matrix cho pull request và matrix rộng cho nightly/release.

Nếu chạy ma trận trên một môi trường dùng chung, phải bảo đảm fixture được cô lập theo job. Nếu không thể cô lập, giới hạn concurrency hoặc cấp môi trường riêng. Một chiến dịch xác minh bản sửa không nên tạo ra sự cố tải làm sai lệch kết quả.

## 13. Theo dõi sau khi gỡ lỗi

Một chiến dịch pass là mốc xác nhận, nhưng chưa kết thúc việc theo dõi. Sau khi merge và deploy, theo dõi:

- Tỷ lệ pass ngay attempt đầu của test đã sửa.
- Số lần test thất bại theo seed, thứ tự, worker và môi trường.
- Tỷ lệ flaky của suite trước và sau bản sửa.
- Số lần retry, timeout và test bị quarantine.
- Thời gian chạy, CPU/RAM, database latency và queue depth.
- Defect được mở lại hoặc lỗi tương tự xuất hiện ở test khác.

Nếu test tiếp tục fail trong CI nhưng không tái hiện trong chiến dịch cục bộ, so sánh runner, tải, dữ liệu, deployment và dependency. Giữ ticket theo dõi nếu còn dấu hiệu không ổn định; không đóng vấn đề chỉ vì một ma trận ngắn đã pass.

## 14. Checklist xác minh bản sửa

- [ ] Đã lưu baseline lỗi gốc, commit, seed, thứ tự và worker.
- [ ] Seed dữ liệu và seed thứ tự được tách độc lập.
- [ ] Có seed từng gây lỗi, seed baseline và seed dữ liệu biên.
- [ ] Đã kiểm tra thứ tự mặc định, đảo ngược và random có seed.
- [ ] Đã kiểm tra tuần tự, song song thấp và mức worker CI sử dụng.
- [ ] Đã thử một số tổ hợp seed/thứ tự/worker theo rủi ro.
- [ ] Đã giữ nguyên điều kiện môi trường hoặc ghi rõ khác biệt.
- [ ] Kết quả từng attempt được lưu; không che fail bằng retry.
- [ ] Danh sách test thực tế, seed và worker được ghi vào metadata.
- [ ] Artifact của mọi lần fail có thể truy cập và không chứa secret.
- [ ] Tiêu chí pass và giới hạn của chiến dịch được ghi trước khi chạy.
- [ ] Đã theo dõi test sau merge/deploy để phát hiện tái xuất hiện.

Kiểm chứng bản sửa qua nhiều seed, thứ tự và mức song song giúp xác nhận test không còn dựa vào một bộ dữ liệu hoặc một lịch thực thi may mắn. Khi mỗi chiều được kiểm soát riêng, các tổ hợp được chọn theo rủi ro và toàn bộ bằng chứng được lưu, nhóm có thể đánh giá bản sửa dựa trên dữ liệu và tái lập điều kiện nếu lỗi xuất hiện trở lại.
