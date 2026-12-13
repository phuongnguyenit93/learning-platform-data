# Refactor, đổi tên tệp và khả năng nhận diện thay đổi của công cụ

Trong đánh giá chất lượng mã liên tục, việc phân biệt **mã mới** với **mã cũ** ảnh hưởng trực tiếp đến issue nào được xem là phát sinh từ một pull request (PR), metric nào được tính vào phạm vi thay đổi và điều kiện nào có thể làm Quality Gate thất bại. Tuy nhiên, thay đổi mã không phải lúc nào cũng là thêm hoặc xóa dòng đơn giản. Một lập trình viên có thể đổi tên tệp, di chuyển module, tách hàm, gom nhiều hàm hoặc tái cấu trúc gần như toàn bộ một tệp mà vẫn giữ nguyên hành vi.

Công cụ phân tích phải suy luận mối liên hệ giữa phiên bản trước và sau để nhận diện những thay đổi đó. Hệ thống quản lý phiên bản (SCM), thuật toán so sánh diff, thông tin blame, baseline và fingerprint của finding đều có thể ảnh hưởng kết quả. Nếu công cụ không nhận diện đúng rename hoặc refactor, một thay đổi vốn là mã cũ có thể bị tính thành mã mới; issue cũ có thể biến mất rồi xuất hiện lại; coverage hoặc duplication có thể thay đổi do phạm vi tính toán.

Vì vậy, khi refactor hoặc đổi tên tệp, nhóm cần hiểu công cụ xác định mã mới như thế nào, bảo đảm CI cung cấp đủ dữ liệu SCM, kiểm tra lại kết quả theo commit và giữ lịch sử issue có thể truy nguyên. Mục tiêu là đánh giá đúng phần thay đổi thực sự, tránh quy kết sai cho PR và vẫn phát hiện được vấn đề mới do quá trình tái cấu trúc tạo ra.

## 1. Vì sao rename và refactor làm việc nhận diện mã mới khó hơn?

Một diff thông thường cho thấy dòng bị xóa và dòng được thêm. Nhưng hai nhóm dòng đó có thể đại diện cho nhiều tình huống khác nhau:

- Tệp được đổi tên nhưng nội dung gần như không đổi.
- Tệp được di chuyển sang thư mục khác và cập nhật import.
- Một hàm được chuyển từ tệp này sang tệp khác.
- Một hàm lớn được tách thành nhiều hàm nhỏ nhưng logic gần như giữ nguyên.
- Nhiều hàm được gom vào một module mới.
- Một phần logic được viết lại để cải thiện thiết kế, đồng thời thay đổi hành vi.
- Tệp cũ bị xóa và một tệp mới được tạo với nội dung tương tự.

Ở góc nhìn văn bản, một lần di chuyển có thể xuất hiện như xóa toàn bộ tệp cũ và thêm toàn bộ tệp mới. Ở góc nhìn lịch sử mã nguồn, đó có thể chỉ là rename hoặc move. Ngược lại, một tệp có tên giống cũ chưa chắc giữ lại cùng nội dung hoặc trách nhiệm. Công cụ phải dùng các dấu hiệu để xác định mối liên hệ và các dấu hiệu này có thể khác nhau giữa nền tảng SCM và scanner.

| Tình huống | Thay đổi nhìn thấy trong diff | Điều cần xác định |
|---|---|---|
| Rename thuần túy | Đường dẫn thay đổi, nội dung hầu như giữ nguyên | Có phải cùng một tệp được đổi tên không? |
| Move thuần túy | Đường dẫn và có thể cả package/import thay đổi | Nội dung nào được chuyển và lịch sử nào cần giữ? |
| Rename kèm sửa nhỏ | Đường dẫn thay đổi, một phần nội dung được sửa | Dòng nào là thay đổi thực sự, dòng nào chỉ được di chuyển? |
| Extract method | Một phần logic rời khỏi hàm cũ và xuất hiện trong hàm mới | Phần logic mới có giữ lịch sử và issue cũ không? |
| Inline method | Logic của hàm cũ được đưa vào nơi gọi | Finding cũ được đối chiếu với vị trí mới thế nào? |
| Rewrite | Nhiều dòng bị thay thế dù mục tiêu chức năng có thể tương tự | Đây là mã mới về mặt nội dung hay tiếp nối của mã cũ? |

Không có một quy tắc chung đảm bảo mọi công cụ nhận diện giống nhau. Cần hiểu hành vi của SCM, scanner và cấu hình phân tích đang dùng.

## 2. Công cụ nhận diện rename như thế nào?

Trong Git, rename thường được nhận diện khi so sánh hai cây mã nguồn. Git không bắt buộc lưu một đối tượng rename riêng cho mỗi lần đổi tên; thay vào đó, các lệnh diff có thể suy luận rằng một tệp bị xóa và một tệp được thêm có nội dung đủ tương đồng để xem là cùng một tệp đã đổi tên.

### So khớp dựa trên mức độ tương đồng

Một cách nhận diện phổ biến là so sánh nội dung tệp cũ và tệp mới theo ngưỡng tương đồng. Nếu đủ tương đồng, diff có thể hiển thị trạng thái rename. Ngưỡng và thuật toán có thể được cấu hình; với thay đổi lớn, kết quả có thể khác khi dùng ngưỡng khác hoặc khi số lượng ứng viên so khớp thay đổi.

Ví dụ minh họa:

```text
src/old/PaymentService.ts  ->  src/payments/PaymentService.ts
```

Nếu nội dung gần như giữ nguyên, Git có thể hiển thị rename. Nếu cùng lúc đổi tên, tách hàm, thay đổi nhiều import và viết lại phần lớn logic, mức tương đồng có thể giảm đến mức công cụ xem đó là xóa tệp cũ và thêm tệp mới.

Lệnh sau có thể giúp reviewer quan sát rename trong diff:

```bash
git diff --summary -M <base-commit> <head-commit>
git diff --find-renames <base-commit> <head-commit>
```

Tùy trường hợp, có thể điều chỉnh ngưỡng nhận diện rename bằng tùy chọn của Git. Đây là công cụ hỗ trợ kiểm tra diff, không phải cam kết rằng scanner sẽ sử dụng cùng một cách nhận diện.

### Theo dõi lịch sử tệp

Git có thể lần theo lịch sử một tệp qua rename bằng các lệnh như:

```bash
git log --follow -- path/to/PaymentService.ts
git blame -M -C -- path/to/PaymentService.ts
```

`--follow` hỗ trợ theo dõi lịch sử một tệp qua rename trong log; `blame` có thể phát hiện một số dòng được di chuyển hoặc sao chép tùy tùy chọn. Những cơ chế này giúp người xem hiểu nguồn gốc dòng mã, nhưng kết quả vẫn phụ thuộc vào cách Git nhận diện và dữ liệu lịch sử có sẵn.

### Rename và copy là hai trường hợp khác nhau

Rename có nghĩa nội dung được chuyển từ đường dẫn cũ sang đường dẫn mới và đường dẫn cũ không còn tồn tại trong phiên bản mới. Copy có nghĩa nội dung được sao chép, trong khi bản gốc vẫn còn. Một số công cụ có thể phát hiện copy hoặc dòng được sao chép, một số khác chỉ tập trung vào rename. Nếu copy bị hiểu nhầm thành rename, công cụ có thể gắn lịch sử sai hoặc bỏ qua một phần mã thực sự được thêm mới.

Vì vậy, khi xem kết quả, hãy kiểm tra cả đường dẫn cũ và mới, trạng thái tồn tại của tệp sau thay đổi, nội dung diff và lịch sử commit. Không chỉ dựa vào nhãn `renamed` trong một giao diện.

## 3. Refactor làm thay đổi nhận diện dòng mã ra sao?

Refactor là thay đổi cấu trúc bên trong nhằm cải thiện khả năng đọc, bảo trì hoặc thiết kế mà không chủ đích thay đổi hành vi bên ngoài. Trong thực tế, một refactor có thể bao gồm rename, move, extract, inline, split, merge và viết lại biểu thức. Dù ý định là giữ nguyên hành vi, công cụ phân tích vẫn có thể xem một phần dòng là mới nếu không tìm được quan hệ tương ứng với baseline.

### Extract method

Giả sử hàm cũ chứa nhiều bước xử lý:

```typescript
function calculateTotal(order: Order): number {
  const subtotal = order.items.reduce(
    (sum, item) => sum + item.price * item.quantity,
    0,
  );
  const discount = subtotal > 100 ? subtotal * 0.1 : 0;
  const shipping = order.isRemote ? 15 : 5;
  return subtotal - discount + shipping;
}
```

Sau refactor, logic được tách thành các hàm nhỏ:

```typescript
function calculateSubtotal(order: Order): number {
  return order.items.reduce(
    (sum, item) => sum + item.price * item.quantity,
    0,
  );
}

function calculateDiscount(subtotal: number): number {
  return subtotal > 100 ? subtotal * 0.1 : 0;
}

function calculateShipping(order: Order): number {
  return order.isRemote ? 15 : 5;
}

function calculateTotal(order: Order): number {
  const subtotal = calculateSubtotal(order);
  return subtotal - calculateDiscount(subtotal) + calculateShipping(order);
}
```

Về nghiệp vụ, phép tính có thể tương đương. Tuy nhiên, diff thể hiện nhiều dòng bị xóa khỏi hàm cũ và các hàm mới được thêm. Công cụ có thể xem các dòng trong hàm mới là mã mới, dù chúng được trích xuất từ logic cũ. Công cụ khác có thể nhận diện một phần dòng di chuyển và giữ được lịch sử. Không thể giả định tất cả scanner sẽ coi hai phiên bản giống nhau.

### Inline method và gom module

Khi inline một hàm, dòng mã cũ được chuyển vào nơi gọi. Issue trước đây gắn với thân hàm có thể không còn ở vị trí cũ. Khi gom nhiều hàm vào một module, file mới có thể chứa cả logic cũ lẫn phần logic mới. Nếu chỉ nhìn tên tệp hoặc số dòng được thêm, nhóm có thể đánh giá sai tỷ lệ mã mới.

### Refactor có thay đổi hành vi

Một PR có thể vừa refactor vừa sửa bug. Ví dụ, nhóm tách hàm tính phí và đồng thời sửa điều kiện miễn phí giao hàng. Phần cấu trúc được chuyển có thể kế thừa lịch sử cũ; điều kiện mới là thay đổi hành vi cần được kiểm tra như mã mới. Vì vậy, nên tách thay đổi cấu trúc và thay đổi logic thành các commit rõ ràng khi có thể, giúp reviewer và công cụ xác định chính xác phần nào là di chuyển, phần nào là sửa đổi thực sự.

## 4. Công cụ xác định mã mới bằng những nguồn nào?

Mỗi nền tảng có thể kết hợp các nguồn thông tin khác nhau. Các nguồn phổ biến gồm:

1. **SCM diff:** so sánh commit của PR với nhánh đích để xác định dòng thêm, sửa và xóa.
2. **Rename detection:** ghép tệp bị xóa với tệp được thêm dựa trên mức tương đồng nội dung hoặc metadata của SCM.
3. **SCM blame/history:** truy nguyên commit đã giới thiệu hoặc thay đổi dòng mã; một số công cụ dùng dữ liệu này để xác định mã mới theo thời gian.
4. **Baseline/new-code period:** sử dụng nhánh đích, commit tham chiếu, phiên bản phát hành hoặc mốc thời gian để xác định phạm vi mới.
5. **Issue fingerprint:** ghép finding hiện tại với finding trước đó dựa trên rule, vị trí, nội dung hoặc đặc điểm nhận diện khác.
6. **Phân tích ngữ nghĩa:** một số công cụ có thể nhận diện cấu trúc hoặc symbol, nhưng khả năng theo dõi qua refactor phụ thuộc công cụ và ngôn ngữ.

Các nguồn này có thể bổ sung cho nhau nhưng không thay thế hoàn toàn. Ví dụ, diff có thể nhận diện rename nhưng issue fingerprint vẫn thay đổi do symbol hoặc cấu trúc hàm đã thay đổi. Blame có thể giữ lịch sử dòng nhưng không chứng minh hành vi nghiệp vụ không đổi.

### Baseline ảnh hưởng kết quả thế nào?

Mã mới thường được xác định so với một mốc tham chiếu. Trong PR, mốc đó thường là commit của nhánh đích tại thời điểm phân tích. Nếu nhánh đích thay đổi, diff có thể thay đổi theo. Với cấu hình theo thời gian hoặc phiên bản, mốc bắt đầu của new-code period cũng ảnh hưởng phạm vi.

Khi kiểm tra một finding hoặc metric, hãy xác nhận:

- Commit SHA của nhánh nguồn và nhánh đích.
- Baseline/reference mà scanner thực sự sử dụng.
- Cách công cụ xác định rename và mã mới.
- Có SCM metadata và lịch sử đầy đủ cần thiết không.
- Các lần phân tích trước dùng cùng cấu hình hay không.

Không so sánh hai kết quả nếu baseline hoặc cách xác định phạm vi đã đổi mà không ghi chú.

## 5. Issue cũ có thể biến mất hoặc xuất hiện lại sau refactor

Finding thường được lưu cùng thông tin như rule ID, đường dẫn tệp, dòng mã, thông điệp và fingerprint. Khi refactor, một hoặc nhiều thuộc tính này có thể thay đổi:

- File được đổi tên hoặc di chuyển.
- Dòng mã dịch chuyển do thêm/xóa nhiều đoạn phía trên.
- Hàm được tách hoặc gom khiến symbol thay đổi.
- Nội dung được viết lại làm fingerprint không còn khớp.
- Rule hoặc scanner thay đổi cách tạo fingerprint.

Do đó, một issue đã tồn tại có thể được công cụ đánh dấu là fixed ở đường dẫn cũ rồi tạo finding mới ở đường dẫn mới, dù vấn đề logic vẫn còn. Ngược lại, một finding có thể được ghép nhầm với issue cũ nếu fingerprint quá rộng.

### Cách đối chiếu finding qua refactor

1. Xem rule ID và nội dung cảnh báo, không chỉ trạng thái hoặc dòng mã.
2. Mở diff để xác định đoạn logic cũ đã đi đâu.
3. Kiểm tra file mới, symbol mới và luồng dữ liệu tương ứng.
4. So sánh fingerprint hoặc issue key nếu scanner cung cấp.
5. Chạy lại phân tích trên commit mới với cùng profile và baseline đã xác định.
6. Nếu cần, tái hiện bằng test để xác định vấn đề logic còn tồn tại hay đã được sửa.

Không đóng issue chỉ vì tệp cũ bị xóa. Cũng không giữ issue mở vô thời hạn nếu logic đã được sửa và bằng chứng mới xác nhận điều đó. Trạng thái phải phản ánh kết quả phân tích hiện tại và lịch sử cần được lưu để truy nguyên.

## 6. Rename và refactor ảnh hưởng metric thế nào?

Các metric như coverage, duplication và complexity có thể thay đổi khi mã được di chuyển hoặc cấu trúc lại. Một phần thay đổi là cải thiện thực sự; phần khác có thể đến từ phạm vi phân tích, mapping report hoặc thuật toán nhận diện.

### Coverage

Coverage report thường chứa đường dẫn tệp và thông tin dòng/nhánh. Sau khi đổi tên hoặc di chuyển tệp, report có thể vẫn trỏ đến đường dẫn cũ nếu bước tạo report, source mapping hoặc cấu hình scanner chưa cập nhật. Kết quả có thể là file không được ghép với mã nguồn, coverage bị thiếu hoặc bị tính vào phạm vi không mong muốn.

Khi rename:

- Cập nhật cấu hình source path và mapping nếu công cụ yêu cầu.
- Bảo đảm report được tạo từ đúng commit và đúng phiên bản mã.
- Kiểm tra log import report để phát hiện file không được nhận diện.
- So sánh line/branch coverage trên cùng phạm vi và baseline.
- Xem test có thực sự bao phủ logic đã di chuyển hay không.

Không diễn giải coverage giảm ngay sau rename là test kém đi nếu report không map được file. Trước tiên phải xác minh dữ liệu đầu vào.

### Duplication

Khi di chuyển code, scanner có thể nhận diện các khối trùng ở vị trí mới hoặc thay đổi phạm vi file. Nếu cùng logic xuất hiện ở cả vị trí cũ và mới trong một commit trung gian, duplication có thể tăng tạm thời. Nếu refactor trích xuất hàm dùng chung, duplication có thể giảm thực sự. Cần xem nội dung và phạm vi được phân tích thay vì chỉ nhìn tỷ lệ.

### Complexity

Extract method có thể làm complexity của hàm lớn giảm, đồng thời tạo thêm một số hàm nhỏ. Tổng complexity toàn module có thể không giảm nhiều, nhưng độ phức tạp tập trung ở từng hàm thay đổi. Một số công cụ tính cognitive complexity khác cyclomatic complexity; việc tách hàm cũng có thể tác động khác nhau lên từng chỉ số.

Khi đánh giá refactor, nên xem phân bố complexity theo hàm, số hàm vượt ngưỡng và khả năng hiểu luồng xử lý. Không chỉ dựa vào tổng metric.

## 7. SCM metadata và cấu hình CI cần đầy đủ

Nhiều công cụ phân tích dựa vào dữ liệu SCM để xác định blame, branch, commit, rename hoặc mã mới. Nếu CI checkout thiếu lịch sử hoặc không cung cấp đúng metadata, công cụ có thể báo thiếu blame, nhận diện sai phạm vi hoặc không đối chiếu được issue.

Các điểm cần kiểm tra trong pipeline:

- Checkout đúng repository, branch và commit được yêu cầu.
- Lịch sử Git đủ sâu cho loại phân tích; shallow clone có thể làm thiếu thông tin blame hoặc baseline tùy scanner.
- Scanner nhận đúng branch name, PR key, target branch và commit SHA.
- Không loại bỏ `.git` hoặc metadata SCM trước khi scanner cần sử dụng.
- Nếu có submodule hoặc monorepo, bảo đảm dữ liệu cho module liên quan được lấy đầy đủ.
- Đường dẫn source, test và coverage report khớp với cấu trúc sau rename.
- Các exclusions không vô tình loại bỏ tệp mới hoặc thư mục đích.

Không phải công cụ nào cũng yêu cầu clone toàn bộ lịch sử. Hãy theo tài liệu của scanner và xem cảnh báo SCM trong log. Nếu nền tảng hỗ trợ fetch depth, chọn độ sâu đủ cho baseline và blame mà công cụ cần; không mặc định rằng một cấu hình checkout ngắn luôn đủ.

Ví dụ cấu hình checkout của CI chỉ mang tính minh họa:

```yaml
steps:
  - name: checkout
    run: fetch_repository_with_required_history
  - name: test
    run: run_tests_and_export_coverage
  - name: analyze
    run: run_scanner_with_commit_branch_and_pr_metadata
```

Tên lệnh thực tế phụ thuộc CI provider và scanner. Điều quan trọng là bước phân tích nhận đúng commit, branch, target branch và SCM metadata.

## 8. Quy trình an toàn khi đổi tên tệp hoặc refactor lớn

Một PR có thể giảm nhiễu và dễ review hơn nếu chia các thay đổi theo mục đích. Với refactor lớn, cân nhắc quy trình sau:

1. **Ghi nhận baseline:** xác định commit nhánh đích, trạng thái issue và metric trước thay đổi.
2. **Tách thay đổi cấu trúc:** thực hiện rename/move hoặc extract/inline trước, hạn chế thay đổi hành vi trong cùng commit nếu có thể.
3. **Kiểm tra diff:** dùng rename detection của SCM, xem các file được ghép và những phần bị xem là xóa/thêm.
4. **Chạy test xác nhận hành vi:** kiểm tra test hiện có và bổ sung test nếu refactor làm lộ vùng chưa được bao phủ.
5. **Chạy phân tích cục bộ:** kiểm tra lint, rule và cấu hình liên quan đến đường dẫn mới.
6. **Chạy CI trên PR:** bảo đảm scanner có SCM metadata, đúng baseline và đúng commit.
7. **Đối chiếu findings:** xem issue cũ đã được nhận diện ở vị trí mới hay chưa; xác minh issue mới thực sự phát sinh.
8. **Đối chiếu metric:** kiểm tra coverage report mapping, duplication và complexity trong cùng phạm vi.
9. **Lưu bằng chứng:** giữ report, scanner version, profile, baseline và trạng thái gate để truy nguyên.

Với thay đổi có thể chia thành nhiều commit, một cách làm hữu ích là commit rename/move riêng trước khi chỉnh sửa logic. SCM và reviewer thường dễ nhận diện lịch sử hơn khi commit chỉ chứa rename. Sau đó, commit tiếp theo thực hiện refactor hoặc thay đổi hành vi. Đây là kỹ thuật hỗ trợ; scanner vẫn cần được xác minh bằng kết quả thực tế.

## 9. Ví dụ: đổi tên và di chuyển một module thanh toán

Giả sử nhóm chuyển tệp `src/legacy/PaymentService.ts` sang `src/payments/PaymentService.ts`, đổi tên một số hàm và tách phần tính phí thành module riêng. PR có các kết quả sau:

| Kết quả CI | Khả năng nguyên nhân | Cách xác minh |
|---|---|---|
| Toàn bộ tệp mới bị tính là new code | Scanner không nhận diện rename hoặc diff similarity thấp do refactor cùng lúc | Kiểm tra SCM diff, baseline, rename detection và log scanner |
| Finding cũ xuất hiện lại ở đường dẫn mới | Fingerprint phụ thuộc path/line hoặc symbol đã thay đổi | So sánh rule, logic, vị trí mới và lịch sử issue |
| Coverage của tệp mới bằng 0 hoặc không có dữ liệu | Coverage report vẫn trỏ đường dẫn cũ | Kiểm tra report path, source mapping và import log |
| Duplication tăng tạm thời | Logic được copy sang module mới trước khi xóa bản cũ hoặc scanner nhận diện khác | Kiểm tra diff giữa hai phiên bản và các khối mã trùng |
| Complexity của hàm chính giảm | Extract method đã tách trách nhiệm | Xem complexity theo từng hàm và kiểm tra test hành vi |

Nhóm kiểm tra diff và xác nhận tệp cũ được rename, nhưng phần tính phí được tách thành các hàm mới. Họ cập nhật mapping coverage để report trỏ đúng đường dẫn, xác minh finding cũ ở logic mới và chạy test cho các nhánh nghiệp vụ. Sau khi CI chạy lại với baseline đúng, kết quả mã mới phản ánh phần logic thực sự được thêm hoặc thay đổi; lịch sử issue được duy trì theo bằng chứng.

Nếu scanner vẫn xem toàn bộ tệp là mới do mức độ viết lại quá lớn, nhóm cần hiểu đây là giới hạn nhận diện của công cụ. Có thể xem xét đối chiếu thủ công hoặc sử dụng cơ chế issue transition/relocation mà nền tảng hỗ trợ. Không tự động loại trừ cả tệp mới khỏi phân tích chỉ để gate đạt, vì như vậy có thể bỏ qua vấn đề mới thực sự.

## 10. Những lỗi thường gặp khi diễn giải kết quả

1. **Cho rằng Git luôn lưu rename như một thao tác riêng:** rename thường được suy luận khi so sánh cây mã; kết quả phụ thuộc nội dung và tùy chọn.
2. **Cho rằng scanner dùng đúng kết quả rename của Git:** scanner có thể có logic, metadata và cách tính mã mới riêng.
3. **Coi mọi dòng thêm sau refactor là logic mới:** nhiều dòng có thể được chuyển từ vị trí khác; cần xem lịch sử và diff.
4. **Coi rename thuần túy luôn giữ nguyên issue:** fingerprint hoặc path có thể thay đổi khiến issue bị đóng/mở lại.
5. **Bỏ qua coverage report sau move:** đường dẫn cũ có thể khiến report không map được mã mới.
6. **Tắt phân tích trên thư mục mới:** có thể che giấu issue thực sự phát sinh trong phần logic được chuyển hoặc viết lại.
7. **So sánh metric với baseline khác:** thay đổi baseline, exclusions hoặc scanner version có thể tạo khác biệt không đến từ chất lượng mã.
8. **Dùng shallow checkout mà không kiểm tra SCM warnings:** thiếu lịch sử có thể làm blame hoặc new-code detection không đầy đủ.
9. **Gộp rename, refactor và thay đổi hành vi trong một diff lớn:** khó xác định nguồn gốc issue và làm reviewer mất nhiều thời gian.

## 11. Checklist review cho PR có rename hoặc refactor

- [ ] Commit nguồn, commit đích và baseline được xác định rõ.
- [ ] SCM diff nhận diện đúng file rename/move hoặc đã ghi nhận giới hạn nhận diện.
- [ ] Các file cũ và mới được đối chiếu; không có bản sao ngoài ý muốn.
- [ ] SCM metadata và blame đủ cho scanner.
- [ ] Coverage report được map với đường dẫn sau thay đổi.
- [ ] Finding cũ được kiểm tra tại vị trí mới; finding mới được xác minh theo rule.
- [ ] Complexity được xem theo từng hàm và đúng loại metric.
- [ ] Duplication được xem trên cùng phạm vi và cùng cách tính.
- [ ] Test xác nhận hành vi không thay đổi ngoài mục đích của PR.
- [ ] Kết quả gate gắn với đúng commit, baseline và phiên bản cấu hình.

## 12. Nguyên tắc thực hành

- Xem rename và refactor là những thay đổi cần được nhận diện bằng diff, SCM history và ngữ cảnh mã.
- Không giả định công cụ nào cũng dùng cùng thuật toán rename hoặc cùng định nghĩa new code.
- Tách rename/move khỏi thay đổi hành vi thành commit riêng khi có thể.
- Bảo đảm CI checkout và truyền đủ metadata SCM theo yêu cầu của scanner.
- Kiểm tra issue fingerprint và vị trí finding sau khi đổi tên, di chuyển hoặc tách/gom hàm.
- Xác minh coverage report mapping và phạm vi metric trước khi kết luận chất lượng thay đổi.
- Giữ baseline, scanner version, profile và artifact để so sánh các lần chạy.
- Không loại trừ rộng phần mã vừa refactor chỉ để tránh gate thất bại; xử lý vấn đề dữ liệu hoặc nhận diện theo đúng nguyên nhân.

Khi nhóm hiểu cách SCM và scanner nhận diện rename, refactor và mã mới, kết quả continuous inspection sẽ phản ánh chính xác hơn lịch sử codebase. Điều này giúp giữ liên kết giữa finding cũ và logic đã di chuyển, phát hiện vấn đề mới trong phần thay đổi thực sự và đưa ra quyết định Quality Gate có căn cứ.
