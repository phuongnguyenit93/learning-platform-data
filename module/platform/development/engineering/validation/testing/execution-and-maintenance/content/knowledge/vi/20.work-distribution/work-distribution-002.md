# Cân bằng shard bằng thời lượng thực tế của test

Chia test suite thành nhiều shard giúp các runner thực thi đồng thời và rút ngắn thời gian phản hồi của CI. Tuy nhiên, số lượng test trong mỗi shard bằng nhau không có nghĩa là thời gian chạy bằng nhau. Một shard có vài test tích hợp kéo dài có thể khiến các shard khác hoàn tất sớm rồi chờ runner cuối cùng. Muốn giảm thời gian chờ, cần phân phối test dựa trên **thời lượng thực tế đã đo**, đồng thời tính đến chi phí khởi tạo và các ràng buộc về tài nguyên.

Trong hoạt động kiểm thử, cân bằng shard là một phần của quản lý thời gian thực thi và năng lực runner. Dữ liệu thời lượng giúp dự đoán thời gian CI, chọn số worker phù hợp, nhận diện test chậm và phát hiện khi một thay đổi làm suite tăng thời gian bất thường. Kết quả phân phối cần tái lập được để nhóm có thể giải thích vì sao một test được đưa vào shard cụ thể và chạy lại cùng cách phân chia khi điều tra lỗi.

## 1. Vì sao chia đều số lượng test chưa đủ?

Giả sử có 8 test được chia cho 4 shard. Mỗi shard nhận đúng 2 test, nhưng thời lượng của từng test khác nhau:

| Shard | Test | Tổng thời lượng |
| --- | --- | ---: |
| A | 2 giây + 3 giây | 5 giây |
| B | 4 giây + 5 giây | 9 giây |
| C | 6 giây + 7 giây | 13 giây |
| D | 8 giây + 40 giây | 48 giây |

Thời gian hoàn tất của cả suite song song gần bằng thời gian shard chậm nhất, cộng phần điều phối và thu thập kết quả. Trong ví dụ này, ba shard đã hoàn thành nhưng CI vẫn phải chờ shard D. Chỉ nhìn số lượng test sẽ không phát hiện sự mất cân bằng.

Mục tiêu thường là giảm **makespan** — thời gian từ lúc bắt đầu các shard đến khi shard cuối cùng hoàn tất. Với tổng thời lượng công việc cố định, ta muốn phân phối sao cho tải dự kiến giữa các shard gần nhau, nhưng vẫn giữ các test chạy đúng điều kiện và không tranh chấp tài nguyên.

## 2. Thu thập và chuẩn hóa thời lượng

Đầu vào quan trọng nhất là lịch sử thời lượng theo định danh test ổn định. Với mỗi test, nên lưu:

- Định danh test đầy đủ, gồm module/package, lớp và tên test hoặc test case ID.
- Thời gian bắt đầu, kết thúc và thời lượng thực thi được runner báo cáo.
- Commit, nhánh, test suite version và pipeline run ID.
- Runner image, loại máy, CPU/RAM, hệ điều hành và runtime.
- Môi trường, dataset hoặc snapshot, cấu hình và trạng thái cache nếu chúng ảnh hưởng đến thời gian.
- Trạng thái pass/fail/skip/cancelled, số lần retry và thông tin test bị timeout.

Không nên trộn thời lượng từ các môi trường khác biệt mà không ghi nhận khác biệt đó. Một test chạy trên runner 16 vCPU có thể có thời lượng rất khác trên runner 2 vCPU. Nếu nhiều loại runner được dùng, duy trì số liệu riêng theo loại runner hoặc chuẩn hóa bằng mô hình đã được kiểm chứng.

**Đo cùng một đại lượng:** nếu mục tiêu là cân bằng thời gian chờ của shard, hãy dùng thời gian thực tế mà runner phải dành cho test, bao gồm phần chờ I/O và dịch vụ ngoài. Thời gian CPU thuần có thể hữu ích cho phân tích hiệu năng nhưng không phản ánh đầy đủ thời gian hoàn tất. Cũng cần tách thời gian setup dùng chung, khởi động container, cài dependency và thu thập artifact nếu các chi phí đó xảy ra một lần cho mỗi shard.

### Chọn ước lượng từ lịch sử

Một test có thể chạy nhanh hoặc chậm tùy tải hệ thống. Vì vậy, không nên lập lịch chỉ từ một lần đo. Có thể dùng các thống kê sau:

| Cách ước lượng | Khi phù hợp | Điểm cần lưu ý |
| --- | --- | --- |
| Trung vị của các lần chạy gần đây | Thời lượng có một số lần bất thường | Ít bị kéo lệch bởi một lần chậm đột biến |
| Trung bình có trọng số theo thời gian | Thời lượng thay đổi dần theo code hoặc môi trường | Chọn hệ số giảm trọng số cũ và theo dõi độ ổn định |
| Phân vị cao, ví dụ P75 hoặc P90 | Muốn lập lịch thận trọng cho test biến động | Có thể làm ước lượng tổng tải lớn hơn thực tế thường gặp |
| Thời lượng gần nhất | Test vừa được thay đổi lớn | Dễ bị ảnh hưởng bởi nhiễu của một lần chạy |

Một cách khởi đầu thực tế là lấy trung vị của một số lần chạy gần nhất trong cùng loại runner, bỏ qua các lần bị hủy trước khi test thực sự chạy và gắn cờ timeout. Nếu test vừa được sửa hoặc đổi dữ liệu lớn, giảm trọng số lịch sử cũ hoặc dùng số đo mới sau khi xác minh. Đối với test mới chưa có lịch sử, ước lượng theo nhóm tương tự (chẳng hạn unit, integration, browser) và cập nhật sau lần chạy đầu tiên.

Không xóa các quan sát bất thường một cách tự động. Một lần chạy rất chậm có thể là nhiễu của runner, nhưng cũng có thể là dấu hiệu regression hoặc dịch vụ ngoài đang suy giảm. Giữ số liệu gốc và gắn nhãn nguyên nhân đã biết để bộ lập lịch và quy trình theo dõi có thể phân biệt.

## 3. Phân phối bằng thuật toán LPT

Một chiến lược đơn giản và hiệu quả cho các test độc lập là **Longest Processing Time first (LPT)**:

1. Sắp xếp test theo thời lượng dự kiến giảm dần.
2. Lấy test dài nhất tiếp theo.
3. Gán test đó vào shard hiện có tổng tải dự kiến nhỏ nhất.
4. Lặp lại cho đến khi mọi test đã được phân phối.

Ý tưởng là đặt các test dài trước, khi các shard còn tương đối cân bằng. Nếu chỉ phân phối tuần tự theo tên test, những test dài có thể vô tình tập trung vào một shard.

Ví dụ, với thời lượng dự kiến `[40, 8, 7, 6, 5, 4, 3, 2]` và 4 shard, LPT tạo ra một phân phối gần cân bằng:

| Shard | Các test theo thời lượng | Tổng dự kiến |
| --- | --- | ---: |
| A | 40 | 40 giây |
| B | 8 + 3 + 2 | 13 giây |
| C | 7 + 4 | 11 giây |
| D | 6 + 5 | 11 giây |

Ví dụ này vẫn có shard A dài vì một test 40 giây không thể chia nhỏ bằng cách phân phối test. Tổng thời lượng của test đó đã đặt ra một giới hạn cho thời gian hoàn tất. Nếu test này chiếm phần lớn thời gian suite, cần xem xét tối ưu hoặc chia nhỏ chính test đó nếu ngữ nghĩa kiểm thử cho phép.

Đoạn mã dưới đây minh họa bộ phân phối LPT. `durations` là ánh xạ từ test ID sang thời lượng ước lượng tính bằng giây:

```python
def assign_shards(durations, shard_count):
    if shard_count < 1:
        raise ValueError("shard_count must be positive")

    shards = [[] for _ in range(shard_count)]
    loads = [0.0] * shard_count

    ordered = sorted(
        durations.items(),
        key=lambda item: (-item[1], item[0]),
    )

    for test_id, seconds in ordered:
        shard_index = min(
            range(shard_count),
            key=lambda index: (loads[index], index),
        )
        shards[shard_index].append(test_id)
        loads[shard_index] += seconds

    return shards, loads
```

Sắp xếp phụ theo `test_id` và chọn shard có chỉ số nhỏ hơn khi tải bằng nhau giúp kết quả ổn định nếu đầu vào không đổi. Tính ổn định này rất quan trọng khi cần chạy lại cùng commit và cùng dữ liệu thời lượng. LPT là heuristic thực dụng; nó không bảo đảm tìm được phân phối tối ưu tuyệt đối cho mọi bộ test.

## 4. Tính chi phí ngoài thời lượng test

Tổng thời lượng test không phải lúc nào cũng là toàn bộ thời gian của shard. Mỗi shard có thể phải cài dependency, khởi động database, tạo browser, nạp fixture, tải image hoặc thu thập report. Một số chi phí lặp lại ở mọi shard, một số chỉ phát sinh một lần.

Mô hình đơn giản có thể ước lượng thời gian shard như sau:

\[
T_{shard} = T_{setup} + \sum_{i \in shard} T_i + T_{teardown} + T_{collect}
\]

Trong đó `T_setup`, `T_teardown` và `T_collect` là chi phí dự kiến của shard. Nếu chi phí setup phụ thuộc loại test hoặc số tài nguyên cần tạo, có thể đưa chúng vào trọng số từng test hoặc nhóm test. Tránh cộng cùng một chi phí hai lần, ví dụ setup database chỉ chạy một lần cho cả shard thì không được tính như setup riêng cho từng test.

Nếu một shard có nhiều test cần khởi động cùng một dịch vụ, nhóm chúng có thể giảm chi phí setup. Tuy nhiên, chỉ nhóm khi vòng đời tài nguyên và trạng thái test được cô lập đúng cách. Việc gom test để tái sử dụng trạng thái có thể làm xuất hiện dependency theo thứ tự hoặc khiến test song song tranh chấp dữ liệu.

## 5. Xử lý ràng buộc khi phân shard

Không phải mọi test đều có thể đưa tùy ý vào bất kỳ shard nào. Trước khi chạy thuật toán, xác định các ràng buộc:

| Ràng buộc | Cách xử lý |
| --- | --- |
| Test yêu cầu thiết bị, hệ điều hành hoặc browser cụ thể | Phân phối trong nhóm runner tương thích |
| Test cần chạy tuần tự hoặc khóa tài nguyên dùng chung | Đưa vào hàng đợi riêng hoặc dùng cơ chế lock có giới hạn |
| Test phải chạy cùng fixture hoặc một workflow nhiều bước | Giữ nhóm thành một đơn vị lập lịch và dùng tổng thời lượng nhóm |
| Test có thời gian chờ lớn hoặc phụ thuộc dịch vụ ngoài | Ghi nhận thời lượng theo môi trường và theo dõi độ biến động |
| Test mới chưa có lịch sử | Dùng ước lượng từ nhóm tương tự, sau đó cập nhật số đo |
| Test không ổn định hoặc thường retry | Lưu cả thời lượng lần đầu và chi phí retry; điều tra flaky test riêng |

Nếu một nhóm test phải ở cùng shard, thuật toán nên xem cả nhóm là một công việc với thời lượng bằng tổng thời lượng dự kiến cộng chi phí setup chung. Nếu một test phải độc quyền tài nguyên, chỉ cân bằng tải là chưa đủ; cần semaphore, lock hoặc shard chuyên dụng để tránh xung đột.

Không dùng cùng một database record, thư mục đầu ra hoặc tài khoản có thể thay đổi cho nhiều shard nếu chúng chạy đồng thời. Cấp namespace hoặc dữ liệu riêng theo shard/run, và ghi rõ cách dọn dẹp. Shard cân bằng về thời gian nhưng gây va chạm tài nguyên sẽ tạo lỗi khó tái hiện và làm mất lợi ích của chạy song song.

## 6. Tích hợp vào CI/CD

Một pipeline sharding thường có hai pha:

1. **Lập lịch:** lấy danh sách test và thời lượng lịch sử, áp dụng ràng buộc, tạo manifest phân phối.
2. **Thực thi:** khởi chạy các runner theo shard, mỗi runner đọc phần việc của mình và xuất report kèm shard ID.

Manifest nên ghi commit SHA, phiên bản bộ lập lịch, số shard, test ID trong từng shard, thời lượng dự kiến và nguồn số liệu. Khi chạy xong, cập nhật thời lượng thực tế để lần sau lập lịch tốt hơn.

Ví dụ manifest rút gọn:

```json
{
  "commit": "a1b2c3d4e5f6",
  "scheduler": "lpt-v1",
  "shard_count": 3,
  "shards": [
    {
      "id": 0,
      "estimated_seconds": 42.5,
      "tests": ["api.test_create", "api.test_update"]
    },
    {
      "id": 1,
      "estimated_seconds": 40.2,
      "tests": ["web.test_login", "web.test_profile"]
    },
    {
      "id": 2,
      "estimated_seconds": 41.1,
      "tests": ["db.test_migration", "db.test_rollback"]
    }
  ]
}
```

Runner của mỗi shard cần nhận cùng manifest và chỉ thực thi đúng test ID đã được gán. Cách gọi cụ thể phụ thuộc test framework: một số framework hỗ trợ danh sách test theo file, một số hỗ trợ test ID hoặc filter expression. Không giả định `shard 1/3` có cùng ý nghĩa giữa các framework; xác minh cơ chế phân shard của runner đang dùng.

Ví dụ cấu hình matrix ở mức khái niệm:

```yaml
jobs:
  test-shard:
    strategy:
      fail-fast: false
      matrix:
        shard: [0, 1, 2]
    steps:
      - name: Checkout
        uses: actions/checkout@v4
      - name: Run assigned tests
        run: ./ci/run-shard.sh manifest.json ${{ matrix.shard }}
      - name: Upload shard report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: test-report-${{ matrix.shard }}-${{ github.run_id }}
          path: reports/shard-${{ matrix.shard }}/
```

`run-shard.sh` ở đây là script minh họa của dự án: nó đọc manifest, thiết lập môi trường và chuyển danh sách test cho runner. Pipeline cần kiểm tra mọi shard đã hoàn tất hoặc được đánh dấu trạng thái rõ ràng trước khi tổng hợp kết quả. Nếu một shard không khởi chạy, không được xem suite là pass chỉ vì các shard còn lại xanh.

## 7. Theo dõi chất lượng phân phối và cập nhật mô hình

Sau mỗi lần chạy, so sánh thời lượng dự kiến với thực tế. Các chỉ số hữu ích gồm:

- **Makespan:** thời gian từ lúc shard đầu tiên bắt đầu đến lúc shard cuối cùng hoàn tất.
- **Shard duration:** thời gian thực tế của từng shard, bao gồm setup và thu thập report.
- **Load spread:** chênh lệch giữa shard dài nhất và ngắn nhất.
- **Utilization:** tỷ lệ thời gian runner bận thực thi so với thời gian chờ/nhàn rỗi trong job.
- **Prediction error:** sai khác giữa thời lượng dự kiến và thực tế theo từng test hoặc shard.
- **Scheduling overhead:** thời gian tạo manifest, khởi tạo runner và đồng bộ kết quả.

Một thước đo đơn giản cho độ mất cân bằng là:

\[
Spread = T_{max} - T_{min}
\]

Có thể theo dõi thêm tỷ lệ `T_max / average(shard durations)` để so sánh giữa suite có quy mô khác nhau. Đừng chỉ tối ưu độ cân bằng nếu điều đó làm tăng tổng chi phí quá mức, chẳng hạn tạo quá nhiều shard khiến mỗi shard phải cài dependency và khởi động dịch vụ riêng.

Khi thời lượng thực tế lệch xa dự kiến, phân loại nguyên nhân trước khi cập nhật lịch sử: test thay đổi logic, runner bị quá tải, cache lạnh, dịch vụ ngoài chậm, retry, timeout hay setup bị lặp. Nếu một test tăng thời lượng liên tục qua nhiều commit, tạo cảnh báo regression hiệu năng hoặc mở defect thay vì chỉ tăng ước lượng để che khuất vấn đề.

Giữ lại manifest và report theo commit để có thể tái hiện cách chia cũ. Khi số shard thay đổi, test được thêm/xóa hoặc lịch sử được cập nhật, phân phối mới có thể khác; cần ghi phiên bản thuật toán và nguồn dữ liệu để giải thích thay đổi đó.

## 8. Khi nào nên chuyển sang phân phối động?

LPT lập lịch toàn bộ test trước khi chạy, phù hợp khi test độc lập và có lịch sử thời lượng tương đối ổn định. Với suite rất lớn hoặc thời lượng khó dự đoán, có thể dùng **dynamic work queue**:

- Tạo danh sách công việc đã sắp theo thời lượng dự kiến giảm dần.
- Runner rảnh lấy công việc tiếp theo từ hàng đợi dùng chung.
- Khi hoàn tất, runner báo kết quả và lấy việc tiếp theo.
- Hàng đợi kết thúc khi mọi công việc đã được xử lý hoặc bị đánh dấu lỗi.

Phân phối động thường giảm thời gian nhàn rỗi do sai số ước lượng, nhưng cần cơ chế khóa hàng đợi, xử lý runner mất kết nối, chống thực thi trùng và tổng hợp kết quả theo test ID. Nó cũng làm việc tái hiện chính xác thứ tự thực thi phức tạp hơn. Vì vậy, lưu lịch sử nhận việc và hoàn tất theo runner, đồng thời giữ seed hoặc quy tắc ưu tiên khi cần tái hiện.

Nếu test cần thứ tự bắt buộc, khóa tài nguyên hoặc cùng một fixture sống lâu, phải biểu diễn dependency trong hệ thống lập lịch. Đưa tất cả vào một hàng đợi động mà không mô hình hóa dependency có thể làm sai hành vi của suite.

## 9. Tiêu chí hoàn thành

Quy trình cân bằng shard có thể xem là đạt khi:

- Thời lượng được thu thập theo test ID ổn định và có metadata về commit, runner, môi trường và trạng thái.
- Ước lượng sử dụng dữ liệu đủ mới, có cách xử lý test mới, test timeout và các lần chạy bất thường.
- Bộ lập lịch tạo phân phối xác định được từ cùng manifest đầu vào, có xét ràng buộc của test và runner.
- Các shard có tổng thời lượng dự kiến và thời gian hoàn tất thực tế tương đối cân bằng so với mục tiêu CI.
- Dữ liệu, file, tài khoản và dịch vụ được cô lập để các shard chạy đồng thời an toàn.
- Report của từng shard được lưu và tổng hợp; thiếu shard hoặc test chưa chạy không bị tính là pass.
- Thời lượng thực tế được phản hồi vào lịch sử, và các test tăng thời gian kéo dài được điều tra như regression.

Hãy bắt đầu bằng việc thu thập thời lượng của một suite trên cùng loại runner, tạo phân phối LPT và so sánh makespan với cách chia hiện tại. Sau đó bổ sung chi phí setup, ràng buộc tài nguyên và cơ chế cập nhật lịch sử. Khi CI chậm, dữ liệu theo từng test và từng shard sẽ cho biết nên tối ưu test, thay đổi số runner hay cải thiện thuật toán phân phối.
