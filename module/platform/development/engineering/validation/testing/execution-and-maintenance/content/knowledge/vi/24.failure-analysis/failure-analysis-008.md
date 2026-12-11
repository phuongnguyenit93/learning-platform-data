# Phân tích thay đổi gần nhất bằng diff, lịch sử và bisect khi phù hợp

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, khi một test hoặc pipeline bắt đầu thất bại, nhóm cần xác định thay đổi nào đã làm hành vi chuyển từ đúng sang sai. Commit gần nhất là điểm khởi đầu hữu ích, nhưng không mặc định là nguyên nhân. Lỗi có thể xuất hiện từ một thay đổi trước đó, chỉ bộc lộ khi một dependency được nâng cấp, hoặc do dữ liệu và môi trường thay đổi mà không có commit mã nguồn tương ứng.

Phân tích thay đổi gần nhất cần kết hợp ba nguồn: **diff** để xem nội dung thay đổi, **lịch sử Git** để hiểu thời điểm và quan hệ giữa các thay đổi, và **git bisect** để tìm commit đầu tiên làm lỗi xuất hiện khi có một khoảng phiên bản đủ rõ và phép kiểm tra có thể lặp lại. Mỗi công cụ trả lời một câu hỏi khác nhau; kết luận đáng tin cậy cần được xác nhận bằng test hồi quy và bằng chứng gắn với commit.

## 1. Xác định chính xác điều gì đã thay đổi

Trước khi đọc diff, hãy xác nhận lỗi đang điều tra. Ghi lại test ID hoặc job thất bại, kết quả mong đợi, kết quả thực tế, thời điểm, commit, môi trường, dữ liệu, seed, số worker và lệnh chạy. Giữ report, log, trace và artifact của lần thất bại đầu tiên. Nếu lỗi chỉ xuất hiện trên một môi trường, ghi rõ môi trường đó và những môi trường đã chạy đạt.

Phân biệt ba mốc:

- **Last known good:** commit hoặc artifact gần nhất đã được xác minh chạy đạt trong điều kiện có thể so sánh.
- **First known bad:** commit hoặc artifact đầu tiên đã được xác minh có lỗi.
- **Suspected change:** thay đổi đang được xem xét là có thể gây ra lỗi.

Khoảng tìm kiếm đáng tin cậy nằm giữa last known good và first known bad. “Commit mới nhất” chỉ là first known bad nếu đã chạy và xác nhận nó thất bại. Nếu pipeline mới nhất thất bại nhưng commit trước chưa được kiểm tra, cần xác minh mốc trước khi kết luận.

Một thay đổi có thể chỉ làm lỗi dễ xuất hiện hơn, chẳng hạn tăng concurrency khiến race condition vốn đã tồn tại bộc lộ thường xuyên hơn. Vì vậy, cần phân biệt **thay đổi kích hoạt (trigger)**, **defect nền** và **điểm phát hiện lỗi**. Diff thường giúp tìm trigger; điều tra sâu hơn mới có thể xác định defect nền.

## 2. Chuẩn bị bằng chứng trước khi so sánh commit

Thu thập cùng một bộ thông tin cho lần chạy lỗi và lần chạy đạt:

| Nhóm | Thông tin cần ghi |
|---|---|
| Mã nguồn | Commit SHA, branch, tag, trạng thái working tree và submodule revision |
| Kiểm thử | Test ID, suite, lệnh, tham số, expected/actual, retry và thời lượng |
| Môi trường | Runner, OS, kiến trúc, runtime, compiler, browser và package manager |
| Dependency | Lockfile, image/container digest, phiên bản dịch vụ và artifact build |
| Dữ liệu | Migration, fixture, seed, namespace, trạng thái ban đầu |
| Cấu hình | Feature flag, biến môi trường không nhạy cảm, timezone, locale và timeout |
| CI | Run ID, job ID, shard, worker, thời điểm và liên kết report/log |

Không so sánh hai lần chạy nếu chúng khác đồng thời commit, dữ liệu, cấu hình và runner rồi quy mọi khác biệt cho mã nguồn. Khi không thể giữ nguyên tất cả yếu tố, hãy ghi rõ yếu tố nào thay đổi và kiểm tra chúng riêng.

Nếu test có tính chập chờn, chạy lặp lại trên cùng commit để ước lượng tần suất và xác nhận lỗi có thể tái hiện. Không dùng một lần pass ngẫu nhiên làm mốc good. Với lỗi phụ thuộc tải, cần cố định cách tạo tải, mức concurrency và tài nguyên trong các lần so sánh.

## 3. Dùng diff để khoanh vùng nội dung thay đổi

Diff cho biết hai cây mã nguồn khác nhau ở đâu. Bắt đầu bằng tổng quan để nhận diện phạm vi trước khi đọc từng dòng:

```bash
# Xem commit và trạng thái working tree hiện tại
git status --short
git rev-parse HEAD

# Xem danh sách commit gần đây
git log --oneline --decorate -n 20

# So sánh tổng quan hai mốc đã xác định
git diff --stat <last-good>..<first-bad>
git diff --name-status <last-good>..<first-bad>
```

Sau đó đọc diff theo nhóm liên quan đến đường đi của test:

```bash
# Xem nội dung thay đổi, có nhận diện file được đổi tên
git diff --find-renames <last-good>..<first-bad>

# Chỉ xem một vùng hoặc file có liên quan
git diff <last-good>..<first-bad> -- src/payments/ tests/payments/

# Kiểm tra whitespace và lỗi định dạng trong patch
git diff --check <last-good>..<first-bad>
```

Các nhóm thay đổi thường đáng xem:

- Logic nghiệp vụ, điều kiện biên, xử lý lỗi và thứ tự thao tác.
- Test, fixture, mock, assertion, timeout và cấu hình retry.
- Dependency trực tiếp/gián tiếp, lockfile, runtime và công cụ build.
- Schema, migration, seed, dữ liệu mẫu và hợp đồng API.
- Cấu hình CI, số worker, shard, cache, container image và biến môi trường.
- File sinh tự động, script triển khai, quyền file và thay đổi đường dẫn.

Không chỉ đọc file có tên gần với test thất bại. Một thay đổi trong thư viện dùng chung, schema hoặc cấu hình CI có thể tác động đến module khác. Theo dõi dependency và luồng dữ liệu từ test đến thành phần mà test gọi.

### 3.1. Đọc diff theo tác động, không chỉ theo số dòng

Một diff nhỏ có thể thay đổi hành vi lớn, ví dụ đổi toán tử `>` thành `>=`, thay default timeout, đổi thứ tự transaction hoặc bỏ một bước cleanup. Ngược lại, một diff lớn do format hoặc sinh lại file có thể không thay đổi hành vi.

Với mỗi thay đổi nghi ngờ, ghi:

1. Hành vi trước và sau thay đổi.
2. Đường đi thực thi mà thay đổi có thể ảnh hưởng.
3. Test nào đi qua đường đi đó.
4. Điều kiện đầu vào cần thiết để lỗi xuất hiện.
5. Bằng chứng có thể xác nhận hoặc bác bỏ mối liên hệ.

Ví dụ, một thay đổi tăng số worker từ 2 lên 8 có thể làm test dùng chung database thất bại. Cần xác minh các test có tranh chấp cùng dữ liệu hoặc connection pool có bị cạn hay không; chỉ thấy cấu hình concurrency thay đổi chưa đủ để kết luận.

### 3.2. So sánh file cụ thể và thay đổi ở một commit

Khi đã xác định một commit đáng chú ý, dùng `git show` để xem metadata và nội dung patch:

```bash
git show --stat --oneline <commit>
git show --format=fuller --find-renames <commit>

# Lịch sử của một file cụ thể
git log --oneline --follow -- src/payments/order-service.ts

# Ai đã thay đổi các dòng hiện tại và ở commit nào
git blame -L 80,130 -- src/payments/order-service.ts
```

`git blame` giúp tìm lịch sử của các dòng hiện tại, nhưng không chứng minh tác giả hoặc commit được hiển thị là nguyên nhân. Dòng lỗi có thể chỉ là nơi phát hiện một trạng thái sai được tạo từ nơi khác; dòng có thể đã được di chuyển, đổi tên hoặc thay đổi qua nhiều commit. Luôn mở commit và xem ngữ cảnh rộng hơn.

## 4. Dùng lịch sử Git để hiểu chuỗi thay đổi

Lịch sử cho biết các thay đổi được đưa vào theo trình tự nào, thuộc nhánh nào và có quan hệ merge ra sao. Các lệnh hữu ích:

```bash
# Xem đồ thị lịch sử và các nhánh
git log --oneline --graph --decorate --all -n 40

# Xem commit thay đổi một đường dẫn
git log --oneline --follow -- path/to/file

# Xem đầy đủ metadata và patch của commit
git show --format=fuller <commit>

# Xem các commit trong khoảng cần điều tra
git log --oneline --decorate <last-good>..<first-bad>
```

Khi đọc lịch sử, chú ý:

- Commit nào thêm logic, commit nào chỉ refactor, format hoặc cập nhật generated files.
- Thay đổi có được merge từ nhánh khác hay cherry-pick không.
- Có commit revert hoặc hotfix nào sau đó không.
- Nhiều commit có cùng thay đổi một contract hoặc cùng sửa test không.
- Thời điểm commit có khớp với thời điểm lỗi bắt đầu xuất hiện trong CI không.
- Thay đổi dependency hoặc cấu hình có được áp dụng cùng lúc với thay đổi mã nguồn không.

Thời điểm commit và thời điểm phát hiện lỗi có thể cách xa nhau. Pipeline định kỳ, cache, rollout từng phần hoặc test không chạy ở mọi pull request có thể làm defect tồn tại một thời gian trước khi được phát hiện.

### 4.1. Kiểm tra thay đổi ngoài mã nguồn

Nếu diff ứng dụng không giải thích được lỗi, mở rộng phạm vi tìm kiếm. Xem lockfile, Dockerfile, base image, CI workflow, script test, migration, biến cấu hình, secret version, feature flag và phiên bản dịch vụ. Một image tag không cố định có thể trỏ đến nội dung khác dù commit không đổi. Một dependency được cập nhật ngoài lockfile cũng có thể khiến hai môi trường giải quyết phiên bản khác nhau.

Kiểm tra artifact thực tế đã được chạy, không chỉ cấu hình dự kiến. Ghi checksum hoặc digest khi cần. Nếu cùng commit tạo ra artifact khác nhau, điều tra build inputs và môi trường build trước khi quy lỗi cho commit ứng dụng.

## 5. Tạo khoảng good/bad có thể kiểm chứng

Trước khi dùng bisect, xác nhận hai mốc:

- Mốc **good** đã chạy cùng test và đạt trong điều kiện đủ tương đương.
- Mốc **bad** đã chạy cùng test và thất bại có thể tái hiện.

Nếu chỉ có một mốc, hãy tìm thêm pipeline run, artifact hoặc tag đã được xác minh. Có thể chạy lại commit lịch sử trong container hoặc runner tương thích. Không lấy tag phát hành làm good chỉ vì tên tag có chữ stable; cần bằng chứng test hoặc artifact tương ứng.

Nếu test phụ thuộc schema, fixture hoặc dịch vụ bên ngoài, cần đảm bảo các phiên bản đó có thể chạy trên cả hai mốc. Một commit cũ có thể không build được bằng toolchain hiện tại; khi đó, cần tái tạo toolchain lịch sử hoặc đánh dấu commit đó không thể kiểm tra thay vì tự động xem là bad.

## 6. Dùng git bisect khi nào?

`git bisect` thực hiện tìm kiếm nhị phân trong lịch sử commit để tìm commit đầu tiên chuyển từ good sang bad. Công cụ đặc biệt hữu ích khi:

- Đã xác nhận một commit good và một commit bad.
- Khoảng giữa hai mốc có nhiều commit.
- Có một phép kiểm tra tương đối nhanh và ổn định để phân loại commit.
- Lỗi có tính chất tương đối đơn điệu trong khoảng tìm kiếm: sau khi thay đổi gây lỗi xuất hiện, các commit sau tiếp tục biểu hiện lỗi trong điều kiện tương đương.

Không nên dùng bisect một cách máy móc khi test chập chờn, dữ liệu hoặc dịch vụ bên ngoài thay đổi ngẫu nhiên, lỗi chỉ xuất hiện khi có một chuỗi commit kết hợp, hoặc các commit trung gian không thể build/chạy. Trong các trường hợp đó, có thể thu hẹp thủ công, dùng `git bisect skip` cho revision không kiểm tra được, hoặc thiết kế lại phép tái hiện trước.

### 6.1. Chạy bisect thủ công

Ví dụ đã biết `v2.3.0` chạy đạt và `HEAD` chạy lỗi:

```bash
# Bắt đầu phiên tìm kiếm
git bisect start

# Đánh dấu mốc lỗi và mốc đạt
git bisect bad HEAD
git bisect good v2.3.0
```

Git sẽ checkout một commit ở giữa khoảng. Trên commit đó, chạy đúng test tái hiện:

```bash
npm ci
npm run test:regression -- --runInBand
```

Sau khi có kết quả:

```bash
# Nếu lỗi tái hiện
git bisect bad

# Nếu test đạt
git bisect good

# Nếu commit không thể kiểm tra do thiếu dependency/toolchain
git bisect skip
```

Lặp lại cho đến khi Git báo commit đầu tiên làm trạng thái chuyển từ good sang bad. Ghi lại SHA, message, diff và các bằng chứng xác nhận. Kết thúc phiên để đưa working tree về trạng thái trước khi bisect:

```bash
git bisect log
git bisect reset
```

`git bisect reset` đưa repository về vị trí ban đầu của phiên bisect; trước khi bắt đầu, hãy lưu hoặc commit công việc đang làm và kiểm tra `git status` để tránh nhầm lẫn với thay đổi chưa commit.

### 6.2. Tự động hóa bằng git bisect run

Nếu có script tái hiện ổn định, có thể để Git tự chạy trên từng commit:

```bash
git bisect start
git bisect bad HEAD
git bisect good <last-known-good>
git bisect run ./scripts/reproduce-regression.sh
git bisect reset
```

Script cần trả mã thoát theo quy ước của `git bisect run`:

- `0`: commit good, test chạy và đạt.
- `1` đến `127`, ngoại trừ `125`: commit bad, test chạy và xác nhận lỗi.
- `125`: commit này không thể kiểm tra; Git sẽ bỏ qua revision đó nếu có thể.
- Lớn hơn `128`: dừng vì lỗi nghiêm trọng của script hoặc tín hiệu kết thúc.

Không để script trả mã bad khi cài dependency thất bại, dịch vụ chưa sẵn sàng hoặc runner hết tài nguyên. Những trường hợp đó là không thể phân loại và nên trả `125` sau khi ghi log chẩn đoán. Nếu mọi lần chạy đều được đánh dấu skip hoặc không có đủ commit phân loại, bisect không thể đưa ra kết luận đáng tin.

Ví dụ khung script shell:

```bash
#!/usr/bin/env bash
set -u

# Cài dependency và khởi tạo dịch vụ kiểm thử.
if ! npm ci; then
  echo "Cannot prepare dependencies for this revision" >&2
  exit 125
fi

# Chỉ phân loại bad khi test thực sự chạy và xác nhận lỗi.
mkdir -p artifacts
rm -f artifacts/test-report.xml
npm run test:regression -- --runInBand
result=$?

if [ "$result" -eq 0 ]; then
  exit 0
fi

# Các mã lỗi của runner/hạ tầng cần được phân biệt với assertion fail.
# Điều chỉnh phần này theo framework và cách test xuất report của dự án.
if [ -f artifacts/test-report.xml ] && grep -q '<failure' artifacts/test-report.xml; then
  exit 1
fi

echo "Test result is inconclusive; inspect artifacts" >&2
exit 125
```

Đây là khung minh họa; đường dẫn report, định dạng XML và cách phân biệt assertion với lỗi hạ tầng phải được điều chỉnh theo dự án. Không sao chép script vào CI trước khi kiểm tra mã thoát với ít nhất một commit good, một commit bad và một trường hợp không thể chạy.

## 7. Những giới hạn cần biết khi đọc kết quả bisect

Bisect tìm commit đầu tiên theo phép phân loại good/bad mà ta cung cấp. Nó không tự hiểu defect, không xác minh tính nhân quả và không đảm bảo commit được tìm thấy là nguyên nhân gốc.

Một số tình huống dễ làm kết quả sai:

- **Test flaky:** cùng commit có lúc pass, lúc fail. Cần lặp lại và dùng tiêu chí phân loại được xác định trước; nếu vẫn không ổn định, không dùng kết quả nhị phân tự động.
- **Nhiều thay đổi cùng tạo lỗi:** một commit tạo điều kiện, commit sau làm lỗi xuất hiện. Commit được tìm thấy phụ thuộc phép kiểm tra và khoảng lịch sử.
- **Commit trung gian không build được:** đánh dấu skip khi đúng là không thể kiểm tra; không gán bad chỉ vì build hỏng do toolchain.
- **Dependency ngoài repository thay đổi:** cùng commit có thể cho kết quả khác theo thời gian nếu image, package hoặc dịch vụ không được pin.
- **Merge và nhánh song song:** thứ tự tổ tiên có thể khác với thứ tự thời gian. Cần xem đồ thị commit và chọn phạm vi bisect phù hợp.
- **Lỗi không đơn điệu:** một commit làm lỗi xuất hiện, commit tiếp theo tạm che lỗi, rồi commit sau lại làm lỗi xuất hiện. Tìm kiếm nhị phân có thể không xác định được ranh giới theo cách mong muốn.

Với lịch sử có nhiều merge, có thể cân nhắc `git bisect --first-parent` để tìm mốc thay đổi trên nhánh chính, nhưng kết quả sẽ trả lời câu hỏi khác với bisect qua mọi commit tổ tiên. Ghi rõ chiến lược đã dùng và kiểm tra diff của commit tìm được cùng các commit liên quan.

## 8. Xác nhận commit nghi ngờ bằng thực nghiệm

Khi diff, lịch sử hoặc bisect chỉ ra một commit, cần kiểm tra lại trước khi gán nguyên nhân:

1. Chạy test tái hiện trên commit trước thay đổi và xác nhận đạt.
2. Chạy cùng test trên commit nghi ngờ và xác nhận lỗi xuất hiện.
3. Giữ nguyên môi trường, dependency, dữ liệu, seed, lệnh và số worker.
4. Đọc diff để chỉ ra cơ chế cụ thể có thể dẫn đến lỗi.
5. Nếu phù hợp, áp dụng tạm thời phần thay đổi nghi ngờ lên commit good hoặc hoàn nguyên riêng phần đó trên commit bad để kiểm tra dự đoán.
6. Chạy lặp lại đủ số lần nếu lỗi phụ thuộc thời điểm hoặc tải.
7. Kiểm tra các test liên quan để xem tác động có đúng phạm vi dự đoán không.

Nếu bỏ phần thay đổi nghi ngờ khiến lỗi biến mất và đưa lại thay đổi khiến lỗi tái hiện trong cùng điều kiện, bằng chứng nhân quả mạnh hơn. Tuy nhiên, thao tác này vẫn cần kiểm tra dependency và tác động tương tác với các thay đổi khác.

Phân biệt **commit đầu tiên làm test thất bại** với **nguyên nhân gốc đã xác minh**. Commit có thể chỉ làm lộ một giả định sai đã tồn tại, ví dụ tăng tải khiến race condition trong test hoặc sản phẩm xuất hiện. Báo cáo cần nói rõ mức độ chắc chắn và phạm vi đã kiểm tra.

## 9. Chọn cách khắc phục sau khi tìm được thay đổi

Không phải lúc nào cũng nên revert commit tìm được. Quyết định phụ thuộc vào mức độ ảnh hưởng, độ chắc chắn của nguyên nhân và mục tiêu thay đổi ban đầu.

| Tình huống | Hướng xử lý thường phù hợp | Bằng chứng cần có |
|---|---|---|
| Thay đổi gây lỗi và không cần giữ lại | Revert có kiểm soát, sau đó chạy regression | Test đạt sau revert và lỗi tái hiện trước revert |
| Thay đổi cần thiết nhưng triển khai sai | Sửa logic hoặc cấu hình | Test tái hiện trước sửa và pass sau sửa |
| Thay đổi làm lộ defect có sẵn | Sửa defect nền, có thể giữ thay đổi kích hoạt | Bằng chứng về điều kiện kích hoạt và test bao phủ defect |
| Dependency mới không tương thích | Pin/điều chỉnh phiên bản hoặc cập nhật tích hợp | Kiểm tra trên phiên bản cũ và mới, contract/regression test |
| Test hoặc fixture sai | Sửa test, dữ liệu hoặc mức cô lập | Chứng minh hành vi sản phẩm đúng và test phản ánh đúng yêu cầu |
| Lỗi chỉ do hạ tầng | Sửa runner, quota, dịch vụ hoặc cấu hình vận hành | Log/metric hạ tầng và lần chạy xác nhận sau khắc phục |

Trên nhánh dùng chung, ưu tiên `git revert` để tạo commit đảo ngược có lịch sử rõ ràng. Tránh viết lại lịch sử bằng reset/force push nếu không có quy trình phối hợp riêng. Nếu cần giữ phần thay đổi tốt và bỏ phần gây lỗi, tạo một bản sửa nhỏ, có test và review thay vì revert toàn bộ một commit lớn.

## 10. Viết test hồi quy từ phát hiện

Sau khi xác định lỗi, tạo test hồi quy ở tầng phù hợp:

- Unit test nếu lỗi nằm trong logic thuần và có thể tái hiện cô lập.
- Component hoặc integration test nếu lỗi xuất hiện ở ranh giới giữa các thành phần.
- Contract test nếu thay đổi API/schema hoặc giao thức gây không tương thích.
- End-to-end test nếu lỗi nằm trong luồng người dùng quan trọng và không thể xác minh đầy đủ ở tầng thấp hơn.
- Test môi trường/CI nếu nguyên nhân liên quan đến cấu hình runner, dependency hoặc cách chia shard.

Test mới cần thất bại trước bản sửa và đạt sau bản sửa trong điều kiện đã ghi nhận. Tránh viết test chỉ khớp với cách triển khai hiện tại mà không xác minh yêu cầu. Nếu lỗi là flaky, kiểm tra nhiều lần và theo dõi tỷ lệ trước/sau; một lần pass không đủ chứng minh đã loại bỏ tính không ổn định.

Khi lỗi phụ thuộc vào concurrency, thêm kiểm thử có đồng bộ hóa rõ ràng, barrier hoặc tải có thể tái tạo. Tránh dùng `sleep` dài để hy vọng race condition xuất hiện. Với lỗi phụ thuộc thời gian, dùng clock giả lập hoặc time provider có thể điều khiển.

## 11. Ví dụ quy trình điều tra hoàn chỉnh

Giả sử integration test `create_refund` bắt đầu fail sau một lần cập nhật gần đây. Nhóm thực hiện:

1. Lưu report và xác nhận lỗi trên commit `B` trong CI; test nhận HTTP 409 thay vì 201.
2. Tìm pipeline gần nhất chạy đạt trên commit `A`; chạy lại `A` và `B` cùng container, seed và lệnh để xác nhận ranh giới.
3. Dùng `git diff --stat A..B` và `git diff A..B -- src/refunds tests/refunds` để xem phạm vi thay đổi.
4. Đọc lịch sử commit trong khoảng; nhận thấy một thay đổi cập nhật thứ tự kiểm tra trạng thái đơn hàng và migration.
5. Dùng bisect với test tái hiện ổn định để xác định commit `C` là commit đầu tiên làm lỗi xuất hiện.
6. Đọc patch của `C`; phát hiện logic kiểm tra trạng thái chạy trước khi transaction được commit trong một nhánh xử lý.
7. Viết test hồi quy tái hiện đúng trạng thái cạnh tranh; xác nhận test fail trên `C` và pass trên bản sửa.
8. Chạy integration suite, full regression liên quan và CI trên môi trường bắt buộc; lưu report gắn với commit sửa.

Đây là ví dụ minh họa. Trong một điều tra thực tế, kết luận chỉ được đưa ra khi log, trace, test và diff hỗ trợ cùng một cơ chế. Nếu bisect tìm được commit `C` nhưng thử nghiệm không chứng minh thay đổi đó gây ra lỗi, cần tiếp tục điều tra thay vì dừng ở tên commit.

## 12. Mẫu ghi nhận phân tích thay đổi

Có thể dùng mẫu sau trong defect hoặc báo cáo kiểm thử:

```markdown
## Phạm vi lỗi
- Run ID / CI job:
- Test ID / module / shard:
- Môi trường:
- Expected / actual:
- Tần suất tái hiện:

## Hai mốc xác minh
- Last known good commit/artifact:
- First known bad commit/artifact:
- Điều kiện được giữ giống nhau:

## Phân tích lịch sử và diff
- Commit trong khoảng:
- File/thay đổi liên quan:
- Cơ chế có thể gây lỗi:
- Thay đổi ngoài mã nguồn đã kiểm tra:

## Bisect (nếu áp dụng)
- Phạm vi good/bad:
- Lệnh tái hiện:
- Cách phân loại good/bad/skip:
- Commit được tìm thấy:
- Log bisect:

## Xác minh nguyên nhân
- Thử nghiệm trước/sau:
- Bằng chứng hỗ trợ:
- Giả thuyết đã bác bỏ:
- Giới hạn còn lại:

## Khắc phục và hồi quy
- Revert hoặc bản sửa:
- Test hồi quy:
- Kết quả CI sau sửa:
- Artifact/report:
```

Mẫu này giúp người đọc biết commit được tìm ra bằng cách nào, điều kiện nào được kiểm soát và phần nào vẫn là giả thuyết. Nếu không dùng bisect, ghi lý do, ví dụ khoảng commit ngắn hoặc phép tái hiện không ổn định.

## 13. Những điều không nên làm

- Không mặc định commit mới nhất là nguyên nhân chỉ vì nó gần thời điểm phát hiện lỗi.
- Không dùng `git blame` để quy trách nhiệm hoặc coi tác giả dòng code là nguyên nhân defect.
- Không chạy bisect với test flaky mà không có tiêu chí phân loại và số lần lặp.
- Không xem lỗi build do thiếu toolchain là bằng chứng test hồi quy thất bại.
- Không thay đổi nhiều điều kiện cùng lúc rồi kết luận một thay đổi cụ thể đã sửa lỗi.
- Không bỏ qua lockfile, image, cấu hình CI, migration hoặc dữ liệu chỉ vì diff ứng dụng không có thay đổi lớn.
- Không xóa report hoặc chỉ giữ kết quả retry cuối cùng.
- Không đóng defect chỉ vì commit nghi ngờ đã được revert; cần chạy test xác nhận trên artifact mới.
- Không force push hoặc viết lại lịch sử nhánh dùng chung khi revert có thể giải quyết vấn đề an toàn hơn.

## 14. Checklist trước khi kết luận commit gây lỗi

- [ ] Có bằng chứng về last known good và first known bad trong điều kiện so sánh được.
- [ ] Đã lưu run ID, commit, test ID, môi trường, dữ liệu, seed và lệnh thực thi.
- [ ] Đã xem diff tổng quan và diff các file liên quan, gồm dependency/config/CI.
- [ ] Đã đọc lịch sử commit, merge, revert và thay đổi trên dependency liên quan.
- [ ] Đã phân biệt commit kích hoạt, defect nền và điểm phát hiện lỗi.
- [ ] Nếu dùng bisect, phép kiểm tra ổn định và mã thoát good/bad/skip đúng quy ước.
- [ ] Commit được tìm thấy đã được chạy lại hoặc xác nhận bằng thử nghiệm độc lập.
- [ ] Các giả thuyết thay thế và yếu tố gây nhiễu đã được xem xét.
- [ ] Nguyên nhân được mô tả theo đúng mức bằng chứng, có nêu giới hạn.
- [ ] Bản sửa hoặc revert có test hồi quy thất bại trước sửa và đạt sau sửa.
- [ ] CI chạy lại trên môi trường bắt buộc và report được liên kết với commit sửa.
- [ ] Log, bisect log, diff và artifact được lưu để truy vết.

Diff giúp hiểu nội dung thay đổi, lịch sử Git giúp đặt thay đổi vào đúng bối cảnh và bisect giúp thu hẹp commit đầu tiên làm phép kiểm tra chuyển trạng thái. Kết quả từ các công cụ này là manh mối có cấu trúc; chỉ khi được xác nhận bằng tái hiện có kiểm soát, bằng chứng liên quan và test hồi quy, nhóm mới có cơ sở kết luận và khắc phục defect một cách đáng tin cậy.
