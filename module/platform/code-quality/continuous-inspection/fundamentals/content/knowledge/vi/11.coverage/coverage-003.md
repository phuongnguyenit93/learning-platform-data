# Mẫu số là phần mã có thể thực thi hoặc nhánh được công cụ nhận diện

Coverage (độ bao phủ kiểm thử) thường được trình bày dưới dạng phần trăm, nhưng phần trăm chỉ có ý nghĩa khi biết rõ **mẫu số đang đếm những gì**. Với line coverage, mẫu số thường là các dòng mã được công cụ xác định là có thể thực thi trong phạm vi phân tích. Với branch coverage, mẫu số là các nhánh hoặc kết quả rẽ nhánh mà công cụ nhận diện. Mẫu số không đơn giản là tổng số dòng trong tệp, số dòng được viết hay mọi đường đi logic mà lập trình viên có thể tưởng tượng.

Mỗi công cụ có thể xây dựng mẫu số theo ngôn ngữ, compiler, bytecode, cách instrumentation, source mapping và cấu hình riêng. Vì vậy, hai báo cáo cùng ghi 85% chưa chắc đo cùng một đại lượng. Để đọc coverage chính xác, cần biết loại coverage, đơn vị được đếm, phạm vi mã, cách xử lý file loại trừ và nguồn báo cáo.

## 1. Mẫu số của coverage có ý nghĩa gì?

Coverage thường được tính bằng tỷ lệ giữa số đơn vị được thực thi và tổng số đơn vị mà công cụ xem là có thể thực thi hoặc cần kiểm tra trong phạm vi đã chọn.

Với line coverage, cách biểu diễn đơn giản là:

\[
\text{Line Coverage} = \frac{\text{Số dòng thực thi được}}{\text{Tổng số dòng có thể thực thi được nhận diện}} \times 100\%
\]

Với branch coverage:

\[
\text{Branch Coverage} = \frac{\text{Số nhánh được thực thi}}{\text{Tổng số nhánh được công cụ nhận diện}} \times 100\%
\]

Tử số và mẫu số phải cùng đơn vị và cùng phạm vi. Không thể lấy số dòng đã chạy chia cho số nhánh được nhận diện, hoặc so sánh một tỷ lệ line coverage với một tỷ lệ branch coverage như thể chúng cùng loại.

Ví dụ, một module có 40 dòng nguồn, nhưng sau khi phân tích cú pháp hoặc mã đã biên dịch, công cụ nhận diện 25 dòng có thể thực thi. Trong test, 20 dòng trong số đó được chạy. Line coverage theo định nghĩa này là 20/25 = 80%, không phải 20/40 = 50%. Các dòng còn lại có thể là comment, dòng trống, dấu ngoặc hoặc khai báo mà công cụ không xem là đơn vị thực thi.

Điều này không có nghĩa mọi dòng không được tính đều không quan trọng. Khai báo kiểu, cấu hình, schema, annotation hoặc biểu thức compile-time có thể ảnh hưởng hành vi hệ thống nhưng không được đo bằng line coverage theo cách thông thường. Chúng cần được kiểm tra bằng phương pháp phù hợp khác.

## 2. Vì sao mẫu số không phải tổng số dòng trong tệp?

Một tệp nguồn thường chứa nhiều loại nội dung:

- Comment, dòng trống và phần trình bày định dạng.
- Khai báo package, import, namespace hoặc kiểu dữ liệu.
- Khai báo hằng số, annotation, decorator hoặc metadata.
- Hàm, câu lệnh, biểu thức và các nhánh điều khiển có thể được thực thi.
- Mã được sinh tự động hoặc mã được công cụ mở rộng trong quá trình biên dịch.
- Đoạn mã bị loại trừ theo cấu hình hoặc nằm ngoài phạm vi dự án.

Không phải mọi nội dung này đều được tính là dòng có thể thực thi. Công cụ có thể phân tích source code trực tiếp, phân tích mã trung gian hoặc bytecode, rồi ánh xạ kết quả trở lại dòng nguồn. Vì thế, mẫu số thường được tạo từ mô hình thực thi mà công cụ hỗ trợ, chứ không phải phép đếm ký tự hoặc dòng vật lý trong editor.

Ví dụ:

```typescript
// Tính phí giao hàng theo khu vực
import { Address } from "./address";

type DeliveryMode = "local" | "remote";

export function calculateFee(mode: DeliveryMode): number {
  if (mode === "remote") {
    return 15;
  }
  return 5;
}
```

Comment, import và khai báo kiểu có thể không được tính như các dòng thực thi. Các dòng chứa câu lệnh `if`, `return` và biểu thức trả về có thể được công cụ đưa vào phạm vi line coverage. Cách đếm chính xác phụ thuộc ngôn ngữ và công cụ; một số biểu thức trên cùng dòng có thể được gộp thành một đơn vị hoặc ánh xạ theo cách khác.

Do đó, không nên tự tính mẫu số bằng cách đếm số dòng hiển thị trong editor. Hãy xem báo cáo chi tiết của công cụ để biết dòng nào được nhận diện là executable và dòng nào nằm ngoài mẫu số.

## 3. Line coverage: mẫu số là các dòng có thể thực thi

Line coverage đo xem các dòng được công cụ xác định là có thể thực thi đã được chạy ít nhất một lần trong quá trình kiểm thử hay chưa. Mỗi dòng có thể được đánh dấu là covered hoặc uncovered theo quy tắc của công cụ.

Ví dụ:

```typescript
function shippingFee(isRemote: boolean): number {
  if (isRemote) {
    return 15;
  }
  return 5;
}
```

Giả sử công cụ nhận diện ba dòng executable trong ví dụ: dòng `if`, dòng `return 15` và dòng `return 5`. Nếu test chỉ gọi hàm với `isRemote = true`, hai dòng đầu được thực thi còn dòng `return 5` chưa được thực thi, nên line coverage theo giả định này là 2/3. Một công cụ khác có thể ánh xạ câu lệnh hoặc dòng nguồn theo cách khác; hãy dùng danh sách executable trong report thực tế để xác nhận mẫu số.

Không nên dùng ví dụ đếm dòng thủ công làm chuẩn cho mọi scanner. Các công cụ có thể tính line coverage từ câu lệnh đã biên dịch, gán nhiều câu lệnh vào một dòng nguồn, hoặc coi một dòng đã được phủ khi một trong các câu lệnh được ánh xạ trên dòng đó được thực thi. Hãy dựa trên định nghĩa của công cụ đang dùng.

### Line coverage không cho biết mọi nhánh đã chạy

Một dòng có thể chứa nhiều điều kiện hoặc nhiều nhánh. Chỉ cần dòng được thực thi một lần, line coverage có thể đánh dấu dòng đó đã được phủ dù không phải tất cả kết quả rẽ nhánh đã được kiểm tra.

Ví dụ:

```typescript
function eligible(age: number, hasAccount: boolean): boolean {
  return age >= 18 && hasAccount;
}
```

Test có thể chạy dòng `return` với `age = 20` và `hasAccount = true`, khiến dòng đó được phủ. Nhưng test chưa chắc đã kiểm tra trường hợp tuổi dưới 18, tài khoản không hợp lệ hoặc hành vi short-circuit của toán tử `&&`. Line coverage có thể cao trong khi branch hoặc condition coverage vẫn thấp.

## 4. Branch coverage: mẫu số là các nhánh được nhận diện

Branch coverage đo số nhánh hoặc kết quả điều khiển đã được thực thi so với tổng số nhánh mà công cụ nhận diện. Một câu lệnh điều kiện thường có ít nhất hai kết quả logic, chẳng hạn điều kiện đúng và điều kiện sai. Các cấu trúc `switch`, toán tử ba ngôi hoặc biểu thức điều khiển khác cũng có thể tạo ra nhánh tùy cách công cụ mô hình hóa.

Ví dụ:

```typescript
function shippingFee(isRemote: boolean): number {
  if (isRemote) {
    return 15;
  }
  return 5;
}
```

Nếu công cụ nhận diện hai nhánh của điều kiện `if`, mẫu số branch là 2. Nếu test chỉ gọi `shippingFee(true)`, tử số là 1 và branch coverage là 1/2 = 50%. Nếu có test cho cả `true` và `false`, cả hai nhánh được thực thi và branch coverage là 2/2 = 100%.

Branch coverage không phải số đường đi hoàn chỉnh của chương trình. Với nhiều điều kiện lồng nhau, số đường đi có thể tăng rất nhanh; branch coverage thường chỉ đo các nhánh cục bộ được công cụ nhận diện, không liệt kê mọi tổ hợp đầu vào hoặc mọi đường thực thi có thể.

### Các cấu trúc tạo nhánh

Tùy ngôn ngữ và công cụ, các cấu trúc sau có thể đóng góp vào mẫu số branch:

- `if/else` và các điều kiện rẽ nhánh.
- `switch/case` hoặc biểu thức tương đương.
- Toán tử điều kiện ba ngôi `condition ? a : b`.
- Các nhánh trong vòng lặp, chẳng hạn điều kiện tiếp tục hoặc thoát.
- Các kết quả của biểu thức logic có short-circuit, nếu công cụ đo ở mức condition hoặc branch phù hợp.
- Các cấu trúc pattern matching hoặc exception handling mà công cụ hỗ trợ.

Không phải scanner nào cũng tính mọi cấu trúc trên giống nhau. Một số công cụ chỉ tính nhánh điều khiển trong bytecode; một số công cụ hỗ trợ condition coverage riêng. Một số loại chuyển luồng như exception có thể không được tính là branch trong công cụ cụ thể. Cần đọc tài liệu và báo cáo chi tiết thay vì giả định mẫu số là tổng số `if` nhân hai.

## 5. Phân biệt line, statement, branch và condition coverage

Các loại coverage có mẫu số khác nhau. Hiểu đúng đơn vị được đếm giúp tránh kết luận sai từ một con số phần trăm.

| Loại coverage | Đơn vị trong mẫu số | Câu hỏi được trả lời | Giới hạn |
|---|---|---|---|
| Line coverage | Dòng nguồn được nhận diện là có thể thực thi | Bao nhiêu dòng executable đã được chạy? | Một dòng có thể chứa nhiều câu lệnh hoặc nhánh |
| Statement coverage | Câu lệnh được công cụ nhận diện | Bao nhiêu câu lệnh đã được thực thi? | Câu lệnh đã chạy không chứng minh mọi kết quả logic đã được kiểm tra |
| Branch coverage | Nhánh/kết quả rẽ nhánh được nhận diện | Bao nhiêu nhánh đã được đi qua? | Không bao phủ mọi tổ hợp điều kiện hoặc mọi đường đi hoàn chỉnh |
| Condition coverage | Điều kiện con hoặc biểu thức Boolean được đo | Mỗi điều kiện con đã nhận cả giá trị true và false chưa? | Không nhất thiết chứng minh từng tổ hợp điều kiện được kiểm tra |
| Function/method coverage | Hàm hoặc phương thức được nhận diện | Bao nhiêu hàm đã được gọi? | Một hàm được gọi một lần vẫn có thể chưa phủ hết logic bên trong |

Ví dụ với điều kiện ghép:

```typescript
function canApprove(amount: number, isManager: boolean): boolean {
  return amount < 1000 && isManager;
}
```

Line coverage có thể ghi nhận dòng `return` đã chạy. Branch coverage có thể xét kết quả của biểu thức điều khiển theo mô hình công cụ. Condition coverage xem từng điều kiện con `amount < 1000` và `isManager` có được kiểm tra ở cả true và false hay không. Các loại coverage này bổ sung cho nhau, không thể thay thế hoàn toàn.

Condition coverage cũng không tự động tương đương với Modified Condition/Decision Coverage (MC/DC). MC/DC yêu cầu chứng minh mỗi điều kiện con có thể tác động độc lập đến kết quả quyết định trong những trường hợp phù hợp; đây là tiêu chí mạnh hơn và thường xuất hiện trong các lĩnh vực có yêu cầu an toàn cao.

## 6. Mẫu số branch không phải mọi đường đi có thể xảy ra

Một chương trình có thể có rất nhiều tổ hợp nhánh. Nếu có nhiều điều kiện độc lập, số đường đi tổng hợp có thể tăng theo cấp số nhân. Branch coverage thường đo từng nhánh mà công cụ nhận diện, không yêu cầu test mọi tổ hợp có thể.

Ví dụ:

```typescript
function calculateDiscount(
  isMember: boolean,
  isHoliday: boolean,
  hasVoucher: boolean,
): number {
  if (isMember && isHoliday) {
    return hasVoucher ? 30 : 20;
  }
  return hasVoucher ? 10 : 0;
}
```

Đoạn mã có nhiều điều kiện và toán tử ba ngôi. Mẫu số branch cụ thể phụ thuộc cách công cụ chuyển các biểu thức thành nhánh. Dù đạt 100% branch coverage theo định nghĩa đó, điều này không nhất thiết chứng minh mọi tổ hợp của ba biến đầu vào đã được kiểm thử. Reviewer cần xem thêm bảng quyết định nghiệp vụ hoặc condition/MC/DC coverage nếu rủi ro yêu cầu.

Không nên gọi branch coverage là path coverage. Path coverage cố gắng bao phủ các đường thực thi, trong khi branch coverage tập trung vào các nhánh riêng lẻ. Với vòng lặp, số đường đi có thể không giới hạn do số lần lặp; công cụ thường sử dụng tiêu chí hữu hạn và cụ thể hơn.

## 7. Những gì có thể làm thay đổi mẫu số

Mẫu số không chỉ phụ thuộc mã nguồn. Nó còn chịu ảnh hưởng từ compiler, scanner, cấu hình và phạm vi báo cáo.

### Ngôn ngữ và cách biên dịch

Ngôn ngữ khác nhau có quy tắc thực thi và cấu trúc trung gian khác nhau. Một số công cụ phân tích source trực tiếp; một số dựa vào bytecode hoặc mã đã biên dịch. Compiler có thể tạo thêm mã tổng hợp, inline hàm, biến đổi cấu trúc hoặc tạo source map. Plugin của ngôn ngữ quyết định cách ánh xạ những đơn vị đó về source.

### Generated code và mã thư viện

Mã sinh tự động, mã vendor hoặc mã được tạo bởi compiler có thể được đưa vào hoặc loại khỏi phạm vi. Nếu cấu hình exclusions thay đổi, mẫu số có thể tăng hoặc giảm dù mã do nhóm viết không thay đổi. Cần ghi rõ phạm vi và lý do loại trừ; không loại bỏ mã chỉ để làm coverage đẹp hơn.

### File và module được phân tích

Một lần chạy có thể chỉ phân tích một module hoặc toàn repository. File test, file cấu hình, thư mục generated, mã mẫu và mã production có thể được xử lý khác nhau. So sánh tỷ lệ khi phạm vi khác nhau có thể gây hiểu nhầm.

### Compiler flags và cấu hình build

Các cờ biên dịch, feature flag ở thời điểm build, target platform hoặc profile build có thể làm thay đổi mã được tạo ra và nhánh mà công cụ nhận diện. Nếu CI build cho nhiều target, cần biết báo cáo được hợp nhất theo cách nào.

### Phiên bản scanner và plugin

Scanner có thể thay đổi thuật toán, hỗ trợ ngôn ngữ hoặc cách đếm đơn vị coverage qua phiên bản. Khi nâng cấp, mẫu số có thể đổi dù source code giữ nguyên. Cần lưu phiên bản và đánh dấu mốc thay đổi trong dashboard.

### Source mapping và report import

Coverage report có thể chứa đường dẫn hoặc vị trí dòng không khớp với source mà scanner đang phân tích, nhất là sau rename, move hoặc transpile. Khi mapping sai, một số dòng có thể không được nhận diện hoặc bị loại khỏi mẫu số. Kiểm tra log import và danh sách file được xử lý trước khi kết luận metric phản ánh chất lượng test.

## 8. Exclusions: khi nào mã không nằm trong mẫu số?

Nhiều công cụ cho phép loại trừ một số tệp hoặc đoạn mã khỏi coverage. Những trường hợp thường được cân nhắc gồm:

- Mã sinh tự động không do nhóm trực tiếp duy trì.
- Mã vendor hoặc thư viện bên thứ ba được đóng gói cùng dự án.
- Tệp chỉ chứa khai báo hoặc adapter rất mỏng mà công cụ không thể đo có ý nghĩa, nếu chính sách cho phép.
- Mã nền tảng hoặc mã đặc thù không được chạy trong môi trường test thông thường.
- Các vùng được loại trừ theo yêu cầu kỹ thuật đã có giải thích và owner.

Exclusion làm giảm mẫu số. Nếu loại trừ quá rộng, coverage có thể tăng mà mức kiểm thử thực tế không đổi. Vì vậy:

1. Đặt exclusions ở phạm vi nhỏ nhất có thể.
2. Ghi lý do và người chịu trách nhiệm.
3. Review thay đổi exclusions như một thay đổi cấu hình chất lượng.
4. Theo dõi tổng số dòng/nhánh bị loại trừ và biến động qua thời gian.
5. Không loại trừ code production khó test chỉ để đạt gate.

Ví dụ, loại trừ thư mục generated code có thể hợp lý nếu mã được tạo lại tự động và nhóm kiểm thử template hoặc generator ở nơi khác. Nhưng loại trừ toàn bộ module nghiệp vụ vì coverage thấp sẽ làm mất ý nghĩa của chỉ số.

## 9. Tính coverage và tổng hợp mẫu số đúng cách

Giả sử một lần chạy có dữ liệu sau:

| Module | Dòng được phủ | Dòng có thể thực thi | Line coverage |
|---|---:|---:|---:|
| `orders` | 180 | 200 | 90% |
| `payments` | 60 | 100 | 60% |
| `shipping` | 45 | 50 | 90% |
| Tổng | 285 | 350 | 81,43% |

Coverage toàn dự án được tính bằng tổng tử số chia tổng mẫu số:

\[
\frac{180 + 60 + 45}{200 + 100 + 50} \times 100\% = 81.43\%
\]

Không nên lấy trung bình cộng đơn giản của ba tỷ lệ module (90%, 60%, 90%) để đại diện cho toàn dự án. Trung bình cộng là 80%, khác với tỷ lệ tổng hợp có trọng số 81,43%, vì các module có số dòng có thể thực thi khác nhau.

Nguyên tắc tương tự áp dụng cho branch coverage: cộng số nhánh được phủ và tổng số nhánh được nhận diện trong cùng phạm vi, rồi tính tỷ lệ. Không lấy trung bình phần trăm từ các báo cáo có mẫu số khác nhau trừ khi mục tiêu rõ ràng là tính trung bình không trọng số giữa các module.

### Mẫu số bằng không

Một file hoặc module có thể không có dòng/nhánh executable theo định nghĩa của công cụ. Khi mẫu số bằng 0, coverage thường nên được thể hiện là `N/A`, `not applicable` hoặc trạng thái tương đương, thay vì tự quy đổi thành 0% hay 100%.

Khi tổng hợp nhiều module, module có mẫu số bằng 0 không đóng góp vào tổng tử số hoặc mẫu số. Nhưng dashboard nên cho biết module đó không có đơn vị được đo, để người xem không hiểu nhầm là đã có test bao phủ đầy đủ.

## 10. Mẫu số của mã mới và mã cũ

Trong continuous inspection, coverage thường được xem ở hai phạm vi:

- **Toàn dự án:** mẫu số gồm các đơn vị executable thuộc toàn bộ phạm vi phân tích tại commit hiện tại.
- **Mã mới/thay đổi:** mẫu số gồm các đơn vị executable mà công cụ xác định là mới hoặc thay đổi so với baseline.

Với PR, baseline thường là commit của nhánh đích hoặc reference do công cụ cấu hình. Cách nhận diện mã mới có thể dựa trên diff, SCM blame, new-code period hoặc cơ chế riêng của scanner. Khi refactor, rename hoặc move, công cụ có thể nhận diện một phần logic cũ thành mã mới nếu không theo dõi được lịch sử.

Khi xem coverage mã mới, hãy xác nhận:

- Commit nguồn, commit đích và baseline.
- Cách công cụ xác định dòng mới/thay đổi.
- Đường dẫn source và report có khớp sau rename/move không.
- Exclusions có nhất quán giữa toàn dự án và mã mới không.
- Mẫu số mới có thay đổi bất thường do scanner hoặc cấu hình không.

Một PR có thể làm coverage mã mới giảm không phải vì test kém đi, mà vì một tệp cũ được di chuyển và bị tính toàn bộ vào new code. Ngược lại, coverage mới có thể tăng giả tạo nếu phần mã chưa test bị loại trừ. Cần kiểm tra diff và danh sách đơn vị executable trước khi quyết định.

## 11. Đọc báo cáo để xác minh mẫu số

Khi một coverage report có kết quả bất thường, không chỉ nhìn phần trăm. Hãy mở chi tiết và kiểm tra:

1. Tổng số dòng hoặc nhánh được nhận diện.
2. Số đơn vị được phủ và chưa được phủ.
3. Danh sách file được đưa vào phân tích.
4. Danh sách file/đường dẫn bị loại trừ.
5. Các cảnh báo về source mapping, compiler hoặc instrumentation.
6. Phiên bản công cụ, plugin, compiler và cấu hình build.
7. Commit SHA, baseline và loại coverage.
8. Report có được tạo từ cùng source revision đang phân tích hay không.

Ví dụ, một lần chạy trước có 1.000 dòng executable và 800 dòng được phủ, coverage 80%. Sau khi nâng scanner, báo cáo có 900 dòng executable và 780 dòng được phủ, coverage 86,67%. Không thể kết luận test đã cải thiện chỉ từ tỷ lệ tăng. Cần xác định 100 dòng biến mất khỏi mẫu số do scanner thay đổi cách nhận diện, exclusions hoặc source mapping.

Nếu report không cung cấp đủ thông tin về mẫu số, hãy xem log và tài liệu scanner hoặc tạo báo cáo chi tiết hơn. Không tự suy diễn số đơn vị được đo từ phần trăm tổng hợp.

## 12. Kết nối mẫu số với Quality Gate

Quality Gate có thể đặt điều kiện coverage tối thiểu, nhưng điều kiện chỉ có ý nghĩa khi mẫu số được xác định ổn định và có thể giải thích.

Một điều kiện gate cần làm rõ:

- Metric là line, branch, statement hay condition coverage.
- Phạm vi là toàn dự án, module hay mã mới.
- Baseline và cách nhận diện mã mới.
- Exclusions và cách xử lý generated code.
- Nguồn report và trạng thái khi report thiếu.
- Scanner/plugin version và cấu hình liên quan.

Ví dụ cấu hình khái niệm:

```yaml
quality_gate:
  scope: new_code
  conditions:
    - metric: new_line_coverage
      numerator: covered_executable_lines
      denominator: recognized_executable_lines
      operator: ">="
      threshold: 80
      unit: percent
      on_missing: fail
```

Ngưỡng 80% chỉ là ví dụ minh họa. Nhóm cần lựa chọn ngưỡng phù hợp với loại dự án, baseline, khả năng kiểm thử và mức rủi ro. Nếu mẫu số không xác định hoặc report thiếu, gate phải thể hiện `unknown`, `not evaluated` hoặc thất bại theo chính sách; không được mặc định là pass.

Không nên chỉ nâng hoặc hạ ngưỡng để xử lý một kết quả bất thường. Trước tiên xác minh mẫu số, loại coverage, baseline, exclusions và dữ liệu đầu vào. Nếu cách đo của scanner thay đổi, đánh giá lại ảnh hưởng trên lịch sử và version hóa cấu hình gate.

## 13. Ví dụ thực tế: vì sao cùng số test nhưng coverage khác nhau?

Một module có 100 dòng nguồn. Công cụ A nhận diện 60 dòng executable; 48 dòng đã được chạy, nên line coverage là 80%. Công cụ B, do khác cách ánh xạ compiler hoặc cấu hình exclusions, nhận diện 50 dòng executable; 45 dòng được chạy, nên coverage là 90%.

Hai báo cáo không nhất thiết mâu thuẫn. Chúng đang dùng mẫu số khác nhau. Trước khi so sánh, nhóm cần kiểm tra:

- Công cụ có cùng loại coverage không?
- Phiên bản scanner và plugin có giống nhau không?
- Các file và exclusions có giống nhau không?
- Có dòng nào không được nhận diện do source mapping không?
- Một công cụ có tính thêm mã sinh tự động hoặc câu lệnh tổng hợp không?
- Cả hai report có được tạo từ cùng commit và bộ test không?

Nếu công cụ B loại khỏi mẫu số một số dòng executable chưa được test, tỷ lệ cao hơn không phản ánh test tốt hơn. Nếu công cụ A tính thêm mã generated code không thuộc phạm vi cần đánh giá, tỷ lệ thấp hơn cũng chưa chắc phản ánh chất lượng test của mã do nhóm viết. Cần thống nhất định nghĩa và phạm vi trước khi so sánh.

## 14. Nguyên tắc thực hành

- Đọc định nghĩa metric của scanner; không đồng nhất tổng dòng nguồn với mẫu số coverage.
- Với line coverage, xác định các dòng executable mà công cụ nhận diện; với branch coverage, xác định các nhánh/kết quả rẽ nhánh được đếm.
- Phân biệt line, statement, branch, condition, MC/DC và function coverage.
- Kiểm tra compiler, instrumentation, source mapping, generated code và exclusions khi mẫu số thay đổi.
- Tổng hợp coverage bằng tổng tử số chia tổng mẫu số trên cùng phạm vi; tránh trung bình cộng các tỷ lệ khi mẫu số khác nhau.
- Khi mẫu số bằng 0, thể hiện trạng thái không áp dụng thay vì tự coi là 0% hoặc 100%.
- Lưu commit, baseline, phạm vi, scanner version và report để giải thích kết quả lịch sử.
- Đối chiếu mẫu số mã mới sau rename/refactor trước khi đánh giá Quality Gate.
- Không thay đổi ngưỡng gate để che giấu report thiếu hoặc mẫu số sai.

Coverage chỉ hữu ích khi người đọc hiểu được đơn vị đang được đếm. Mẫu số là phần mã có thể thực thi hoặc nhánh mà công cụ nhận diện trong phạm vi và cấu hình cụ thể. Khi xác minh được mẫu số, nhóm mới có thể diễn giải phần trăm một cách công bằng, so sánh các lần chạy và đặt Quality Gate dựa trên bằng chứng đáng tin cậy.
