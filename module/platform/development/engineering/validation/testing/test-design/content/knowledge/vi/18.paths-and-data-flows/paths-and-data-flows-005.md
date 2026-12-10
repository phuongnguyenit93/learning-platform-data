# Định nghĩa, sử dụng và cập nhật giá trị trong luồng dữ liệu

Trong một chương trình, giá trị thường được tạo ra ở một bước, được kiểm tra hoặc tính toán ở bước khác, rồi được cập nhật và sử dụng tiếp ở các bước sau. Lỗi có thể xuất hiện khi một giá trị chưa được khởi tạo nhưng đã bị đọc, bị ghi đè trước khi được sử dụng, được cập nhật sai nhánh hoặc một giá trị cũ tiếp tục được dùng sau khi dữ liệu nguồn đã thay đổi.

Kiểm thử luồng dữ liệu (data-flow testing) xem xét mối liên hệ giữa nơi một biến hoặc dữ liệu được **định nghĩa** (definition), nơi nó được **sử dụng** (use), và những điểm làm giá trị đó không còn hiệu lực hoặc bị thay thế. Thay vì chỉ hỏi chương trình đã đi qua dòng mã nào, kỹ thuật này hỏi: giá trị nào đã được tạo, giá trị đó đã đi tới những nơi sử dụng nào, và có bị thay đổi giữa đường hay không?

Đây là cách tiếp cận hữu ích khi kiểm thử tính toán, cập nhật trạng thái, dữ liệu giao dịch, luồng xử lý nhiều bước, bộ nhớ đệm, API và các chức năng có nhiều nhánh. Nó bổ sung cho kiểm thử đường đi và bao phủ cấu trúc bằng cách tập trung vào vòng đời của từng giá trị.

Sau bài học, người học có thể:

- Nhận diện nơi định nghĩa, sử dụng và hủy hiệu lực của một giá trị.
- Phân biệt sử dụng trong phép tính với sử dụng trong điều kiện rẽ nhánh.
- Xác định cặp definition-use (DU pair) và đường đi DU không bị định nghĩa lại.
- Phân biệt các tiêu chí bao phủ all-definitions, all-uses và all-DU-paths.
- Thiết kế test phát hiện giá trị chưa khởi tạo, giá trị cũ, ghi đè không cần thiết và cập nhật sai.
- Theo dõi dữ liệu qua hàm, nhánh, vòng lặp, cơ sở dữ liệu và các thành phần tích hợp.
- Kết hợp bằng chứng luồng dữ liệu với expected result, assertion và truy vết yêu cầu.

## 1. Định nghĩa, sử dụng và hủy hiệu lực của dữ liệu

### 1.1. Định nghĩa (definition)

Một **definition** là thao tác tạo ra hoặc gán một giá trị mới cho biến hoặc phần tử dữ liệu. Giá trị được định nghĩa có thể đến từ:

- Khai báo và khởi tạo biến.
- Gán giá trị bằng biểu thức.
- Nhận đầu vào từ người dùng hoặc tham số hàm.
- Đọc dữ liệu từ API, tệp hoặc cơ sở dữ liệu.
- Nhận giá trị trả về từ hàm.
- Tăng/giảm hoặc cập nhật biến.
- Gán trường của đối tượng hoặc phần tử mảng.

Ví dụ:

```javascript
let balance = 1000000;          // definition: balance = 1.000.000
balance = balance - 200000;     // definition mới: balance = 800.000
```

Lệnh thứ hai vừa sử dụng giá trị cũ của `balance` để tính toán, vừa định nghĩa một giá trị mới cho cùng biến. Khi phân tích luồng dữ liệu, cần nhận diện cả hai vai trò này.

### 1.2. Sử dụng (use)

Một **use** là nơi chương trình đọc hoặc phụ thuộc vào giá trị hiện tại của biến. Có hai nhóm sử dụng thường gặp:

- **Computational use (c-use):** giá trị được dùng trong phép tính, biểu thức hoặc làm đối số cho thao tác.
- **Predicate use (p-use):** giá trị được dùng trong điều kiện quyết định luồng đi, ví dụ `if`, `while`, `for` hoặc biểu thức điều kiện.

Ví dụ:

```javascript
const remaining = balance - amount; // c-use: balance và amount

if (remaining >= 0) {               // p-use: remaining
  save(remaining);                  // c-use: remaining
}
```

Ở đây `balance` và `amount` được sử dụng để tính `remaining`; sau đó `remaining` được dùng trong điều kiện và lời gọi `save`.

### 1.3. Hủy hiệu lực hoặc ghi đè (kill/redefinition)

Một definition trước đó không còn là definition đang cung cấp giá trị hiện tại sau khi biến bị định nghĩa lại. Trong phân tích luồng dữ liệu, thao tác gán mới thường được xem là **kill** definition cũ đối với biến đó.

Ví dụ:

```javascript
let status = "PENDING"; // D1
status = "APPROVED";    // D2 thay thế D1
sendNotification(status); // use nhận giá trị từ D2
```

Lời gọi `sendNotification` sử dụng `APPROVED`, không sử dụng `PENDING`. Nếu test chỉ kiểm tra rằng hàm được gọi mà không kiểm tra tham số, lỗi truyền giá trị cũ có thể bị bỏ sót.

Trong một số ngữ cảnh, kill còn có thể xảy ra khi biến ra khỏi phạm vi, đối tượng bị giải phóng, dữ liệu bị xóa hoặc trạng thái không còn hợp lệ. Cách mô hình hóa phụ thuộc vào ngôn ngữ và mục tiêu phân tích. Với kiểm thử dữ liệu nghiệp vụ, cần quan tâm cả việc một giá trị cũ còn bị dùng sau khi bản ghi hoặc trạng thái đã thay đổi hay không.

### 1.4. Bảng ví dụ

| Thao tác | Loại | Ý nghĩa |
|---|---|---|
| `let total = 0` | Definition | Tạo giá trị ban đầu cho `total` |
| `total = subtotal - discount` | Definition + c-use | Đọc `subtotal`, `discount`; tạo giá trị mới cho `total` |
| `if (total > limit)` | p-use | Dùng `total` để chọn nhánh |
| `save(total)` | c-use | Dùng `total` làm dữ liệu lưu |
| `total = 0` | Definition/kill | Ghi đè giá trị trước đó |
| `delete order` | Tác động xóa dữ liệu | Có thể làm các use sau của đối tượng không còn hợp lệ theo hợp đồng |

## 2. Vì sao kiểm thử luồng dữ liệu quan trọng?

Nhiều lỗi không xuất hiện vì một câu lệnh hoàn toàn không chạy, mà vì giá trị đi qua sai chuỗi định nghĩa và sử dụng.

Ví dụ:

- Một biến được đọc trước khi được khởi tạo.
- Một giá trị hợp lệ bị ghi đè bởi giá trị mặc định ở nhánh không phù hợp.
- Một phép tính dùng dữ liệu cũ thay vì dữ liệu vừa cập nhật.
- Một biến tích lũy không được đặt lại giữa hai lần chạy.
- Một nhánh cập nhật giá trị nhưng nhánh khác quên cập nhật.
- Một tham số được truyền nhầm sang hàm tiếp theo.
- Một callback cũ ghi đè dữ liệu của lần xử lý mới.
- Một kết quả được tính đúng nhưng lưu nhầm trường hoặc nhầm bản ghi.

Statement coverage có thể cho biết các câu lệnh đã chạy; branch coverage cho biết các nhánh đã được đi qua. Data-flow testing bổ sung câu hỏi về **definition nào đã đi tới use nào**. Vì thế, nó đặc biệt hữu ích khi lỗi liên quan đến dữ liệu tồn tại qua nhiều bước.

## 3. Cặp Definition-Use và đường đi DU

### 3.1. Cặp DU là gì?

Một **definition-use pair (DU pair)** là mối liên hệ giữa một definition của biến và một use có thể nhận giá trị từ definition đó mà không bị một definition khác của cùng biến chen vào trên đường đi.

Ví dụ:

```javascript
let fee = 30000;              // D1
if (eligibleTotal >= 500000) {
  fee = 0;                    // D2
}
return fee;                   // U1
```

Có hai DU pair tới `U1`:

- `D1 -> U1` trên đường đi điều kiện sai.
- `D2 -> U1` trên đường đi điều kiện đúng.

Mỗi test đi theo một đường cụ thể và làm cho một definition tới use tương ứng. Nếu chỉ test giá trị trên ngưỡng, `D2 -> U1` được kiểm tra nhưng `D1 -> U1` chưa được kiểm tra.

### 3.2. Đường đi DU không bị định nghĩa lại

Một đường đi DU (DU path) bắt đầu tại một definition và kết thúc ở một use của cùng biến, đồng thời không có definition khác của biến đó trên đường đi. Điều kiện này thường được gọi là **definition-clear path**.

Ví dụ:

```javascript
let discount = 0;                // D1
if (couponValid) {
  discount = couponAmount;        // D2
}
const payable = subtotal - discount; // U1 của discount
```

Nếu `couponValid` sai, giá trị từ D1 đi tới U1. Nếu `couponValid` đúng, D2 thay thế D1 và giá trị từ D2 đi tới U1. Đường đi từ D1 qua nhánh đúng không phải DU path tới U1 vì D2 đã định nghĩa lại `discount`.

### 3.3. Mô hình luồng điều khiển

Để phân tích DU pair, trước hết cần hiểu luồng điều khiển (control-flow graph, CFG):

- **Node:** khối lệnh hoặc điểm xử lý.
- **Edge:** khả năng chuyển từ node này sang node khác.
- **Path:** chuỗi node/edge có thể được thực thi.
- **Definition/use:** sự kiện tạo hoặc đọc giá trị tại node hoặc trên edge.

Một p-use thường gắn với các cạnh đi ra từ quyết định vì giá trị điều kiện quyết định cạnh nào được chọn. C-use thường gắn với node thực hiện phép tính hoặc thao tác sử dụng.

### 3.4. Ví dụ CFG đơn giản

```mermaid
flowchart TD
    A[Entry: balance, amount được nhận] --> B[D1: currentBalance = balance]
    B --> C{P-use: amount <= currentBalance?}
    C -->|Đúng| D[D2: currentBalance = currentBalance - amount]
    D --> E[U: save currentBalance]
    E --> F[Trả kết quả thành công]
    C -->|Sai| G[U: trả số dư hiện tại và lỗi không đủ tiền]
```

Định nghĩa D1 có thể đi tới p-use tại C và use tại G trên nhánh sai. Trên nhánh đúng, D1 được sử dụng ở vế phải phép trừ tại D, sau đó D2 định nghĩa số dư mới và D2 đi tới `save` và kết quả thành công.

## 4. Ví dụ xuyên suốt: cập nhật số dư khi rút tiền

Giả sử chức năng rút tiền có quy tắc:

1. Đọc số dư hiện tại từ tài khoản.
2. Nếu số tiền yêu cầu nhỏ hơn hoặc bằng số dư, trừ số tiền khỏi số dư.
3. Lưu số dư mới và trả kết quả thành công.
4. Nếu số tiền yêu cầu lớn hơn số dư, từ chối và giữ nguyên số dư.

Mã minh họa:

```javascript
function withdraw(balance, amount) {
  let currentBalance = balance;            // D1

  if (amount <= currentBalance) {          // P-use: amount, currentBalance
    currentBalance = currentBalance - amount; // D2; c-use giá trị D1 và amount
    save(currentBalance);                  // c-use giá trị D2
    return { ok: true, balance: currentBalance }; // c-use D2
  }

  return { ok: false, balance: currentBalance };  // c-use D1
}
```

### 4.1. Các definition và use

| ID | Biến | Vị trí | Loại | Vai trò |
|---|---|---|---|---|
| D1 | `currentBalance` | Gán từ `balance` | Definition | Tạo số dư ban đầu trong hàm |
| U1 | `currentBalance` | Điều kiện `amount <= currentBalance` | p-use | Chọn nhánh đủ tiền hoặc thiếu tiền |
| U2 | `currentBalance` | Vế phải phép trừ | c-use | Lấy số dư cũ để tính số dư mới |
| D2 | `currentBalance` | Gán kết quả phép trừ | Definition | Cập nhật số dư |
| U3 | `currentBalance` | `save(currentBalance)` | c-use | Lưu số dư mới |
| U4 | `currentBalance` | Kết quả thành công | c-use | Trả số dư sau rút |
| U5 | `currentBalance` | Kết quả từ chối | c-use | Trả số dư giữ nguyên |

Tham số `balance` và `amount` cũng được định nghĩa khi hàm nhận đầu vào. `amount` được dùng trong điều kiện và phép trừ; `balance` được dùng khi gán D1.

### 4.2. Các đường đi và DU pair

| Đường đi | Điều kiện | Definition tới use | Kết quả |
|---|---|---|---|
| P1 | `amount <= balance` | D1 → U1 → U2; D2 → U3, U4 | Số dư mới được lưu và trả về |
| P2 | `amount > balance` | D1 → U1 → U5 | Từ chối; số dư không đổi |

Hai đường đi là cần thiết để kiểm tra cả việc cập nhật và việc giữ nguyên dữ liệu. Nếu chỉ chạy P1, test chưa chứng minh nhánh từ chối không làm thay đổi số dư. Nếu chỉ chạy P2, test chưa chứng minh số dư mới được tính và lưu đúng.

### 4.3. Test case mẫu

| ID | Số dư đầu | Số tiền rút | Đường đi | Kết quả mong đợi |
|---|---:|---:|---|---|
| DF-ATM-01 | 1.000.000 | 200.000 | P1 | Thành công; số dư mới 800.000; lưu đúng một lần |
| DF-ATM-02 | 1.000.000 | 1.000.000 | P1 | Thành công; số dư mới 0 nếu rút hết được phép |
| DF-ATM-03 | 1.000.000 | 1.000.001 | P2 | Từ chối; số dư vẫn 1.000.000; không gọi lưu |
| DF-ATM-04 | 0 | 1 | P2 | Từ chối; số dư vẫn 0; không gọi lưu |

Test DF-ATM-02 xác minh biên bằng số dư; DF-ATM-03 xác minh phía vượt số dư một đơn vị. Các giá trị cần được điều chỉnh nếu sản phẩm có phí, số dư tối thiểu hoặc quy tắc không cho rút hết.

### 4.4. Một lỗi mà statement coverage có thể không chỉ ra

Giả sử nhánh thành công bị viết nhầm:

```javascript
currentBalance = currentBalance - amount;
save(balance); // lỗi: lưu số dư ban đầu thay vì số dư mới
```

Các câu lệnh vẫn chạy; statement coverage có thể đạt 100%. Nếu test chỉ kiểm tra `ok: true`, lỗi lưu số dư cũ có thể lọt. Data-flow testing chỉ ra rằng use trong `save` phải nhận definition D2, còn assertion phải xác minh giá trị thực tế được lưu bằng số dư mới.

## 5. Các kiểu lỗi liên quan đến luồng dữ liệu

### 5.1. Sử dụng trước khi định nghĩa

Một biến được đọc trước khi có giá trị hợp lệ trên đường đi hiện tại.

```javascript
function calculateTotal(subtotal, couponValid, couponAmount) {
  let discount;

  if (couponValid) {
    discount = couponAmount;
  }

  return subtotal - discount;
}
```

Khi `couponValid` sai, `discount` chưa được gán nhưng vẫn được sử dụng. Trong JavaScript, giá trị có thể là `undefined`, khiến kết quả không phải con số mong đợi. Trong ngôn ngữ khác, hành vi có thể là lỗi biên dịch, giá trị không xác định hoặc lỗi runtime.

Giải pháp là định nghĩa giá trị mặc định rõ ràng nếu quy tắc yêu cầu:

```javascript
let discount = 0;
if (couponValid) {
  discount = couponAmount;
}
```

Test cần chạy cả nhánh coupon hợp lệ và không hợp lệ, rồi xác minh `payable`.

### 5.2. Định nghĩa nhưng không sử dụng (dead store)

Một giá trị được gán nhưng bị ghi đè trước khi có use:

```javascript
let status = "PENDING";
status = "APPROVED";
status = "ARCHIVED";
save(status);
```

Definition `PENDING` và `APPROVED` không đi tới use `save`. Điều này có thể là mã thừa, nhưng cũng có thể là lỗi nếu hệ thống lẽ ra phải phát sự kiện hoặc lưu trạng thái trung gian. Test cần dựa vào yêu cầu để quyết định có phải lỗi hay không.

### 5.3. Dùng giá trị cũ sau khi cập nhật

Một giá trị được cập nhật nhưng một thao tác sau vẫn dùng bản cũ:

```javascript
const originalTotal = order.total;
const discountedTotal = originalTotal - discount;
saveInvoice(originalTotal); // có thể sai nếu hóa đơn phải dùng giá đã giảm
```

Nếu hợp đồng yêu cầu lưu số tiền sau giảm giá, use phải nhận `discountedTotal`. Test cần kiểm tra cả dữ liệu trả về và dữ liệu được lưu.

### 5.4. Cập nhật sai nhánh

Một biến có thể được cập nhật đúng ở một nhánh nhưng không được cập nhật hoặc cập nhật sai ở nhánh còn lại.

```javascript
let fee = 30000;
if (isPremium) {
  fee = 0;
} else if (hasCoupon) {
  fee = 10000;
}
return fee;
```

Test cần kiểm tra Premium, khách thường có coupon, và khách thường không có coupon. Nếu điều kiện có thể đồng thời đúng, cần xác định ưu tiên và kiểm tra tổ hợp đó.

### 5.5. Giá trị bị ghi đè bởi thao tác reset không đúng lúc

Một biến tích lũy có thể được reset trong vòng lặp hoặc giữa các bước không phù hợp:

```javascript
let total = 0;
for (const item of items) {
  total = 0; // lỗi nếu mục tiêu là cộng dồn toàn bộ item
  total += item.price;
}
```

Với nhiều hơn một phần tử, kết quả chỉ còn giá của phần tử cuối. Test với một phần tử có thể vẫn đạt; cần test hai hoặc nhiều phần tử để kiểm tra chuỗi definition-use qua vòng lặp.

### 5.6. Dữ liệu cũ từ cache hoặc callback

Trong hệ thống bất đồng bộ, một giá trị có thể được định nghĩa từ phiên bản dữ liệu cũ, sau đó dữ liệu nguồn đã thay đổi nhưng callback hoặc cache vẫn sử dụng bản cũ.

Ví dụ, hai yêu cầu cập nhật cùng một hồ sơ. Yêu cầu A đọc phiên bản 4; yêu cầu B cập nhật lên phiên bản 5; sau đó A ghi dữ liệu dựa trên phiên bản 4 và vô tình ghi đè thay đổi của B. Test cần kiểm tra version, optimistic locking hoặc cơ chế đồng bộ theo hợp đồng.

### 5.7. Dùng dữ liệu sau khi đã xóa hoặc giải phóng

Với tài nguyên như file handle, kết nối, iterator hoặc đối tượng có vòng đời, việc đóng hoặc giải phóng có thể làm các use sau không còn hợp lệ. Test cần kiểm tra thứ tự sử dụng và dọn dẹp, đặc biệt khi có exception hoặc cancel.

## 6. Các tiêu chí bao phủ luồng dữ liệu

Coverage luồng dữ liệu được xây dựng dựa trên definition và use có thể tới được trên CFG. Một số tiêu chí phổ biến tăng dần mức độ chi tiết.

### 6.1. All-definitions (All-defs)

Với mỗi definition có ít nhất một use có thể tới được, thực thi ít nhất một đường đi từ definition đó tới một use mà không có definition khác của cùng biến chen vào.

Ví dụ, D1 của `currentBalance` cần được đưa tới ít nhất một use; D2 cũng cần được đưa tới ít nhất một use. All-defs không yêu cầu mọi use của từng definition phải được kiểm tra.

### 6.2. All-uses

Với mỗi definition, thực thi một đường đi definition-clear tới từng use có thể được definition đó cung cấp. Cần xem xét cả c-use và p-use theo mô hình và công cụ.

All-uses mạnh hơn all-defs ở chỗ không chỉ chứng minh mỗi definition đi tới một use nào đó, mà còn bao phủ mọi use khả thi của definition đó.

### 6.3. All-DU-paths

Thực thi mọi đường đi definition-clear có thể có từ mỗi definition tới mỗi use có thể tới được.

Tiêu chí này chi tiết hơn all-uses vì một definition và use có thể được nối bằng nhiều đường đi khác nhau. Với vòng lặp, số đường đi có thể vô hạn nếu không giới hạn số lần lặp; trong thực tế thường xác định phạm vi đường đi đơn giản, đường đi không lặp node hoặc giới hạn vòng lặp theo quy tắc của phương pháp/công cụ.

### 6.4. Bảng so sánh

| Tiêu chí | Mục tiêu | Mức chi tiết | Hạn chế |
|---|---|---|---|
| All-defs | Mỗi definition tới ít nhất một use | Cơ bản | Có thể bỏ sót các use khác của cùng definition |
| All-uses | Mỗi DU pair khả thi được thực thi | Cao hơn | Không nhất thiết bao phủ mọi đường đi giữa cùng cặp DU |
| All-DU-paths | Mọi đường đi DU khả thi trong phạm vi | Chi tiết nhất trong nhóm này | Có thể tăng rất mạnh, đặc biệt khi có vòng lặp |

Theo cách định nghĩa thông dụng, all-DU-paths bao hàm all-uses, và all-uses bao hàm all-defs trong cùng mô hình, cùng phạm vi các DU pair khả thi. Khi dùng công cụ hoặc tiêu chuẩn cụ thể, cần xác nhận chính xác cách định nghĩa và cách xử lý đường đi không khả thi.

### 6.5. C-use và p-use trong tiêu chí bao phủ

Một số biến thể tách c-use và p-use:

- **All-c-uses:** bao phủ các c-use của mỗi definition.
- **All-p-uses:** bao phủ các p-use của mỗi definition.
- **All-c-uses/some-p-uses:** bao phủ mọi c-use và ít nhất một p-use phù hợp khi có.
- **All-p-uses/some-c-uses:** bao phủ mọi p-use và ít nhất một c-use phù hợp khi có.

Các tiêu chí này hữu ích khi nhóm muốn ưu tiên phép tính hoặc điều kiện rẽ nhánh. Không nên chọn tên tiêu chí chỉ dựa vào cách gọi trong tài liệu; hãy kiểm tra định nghĩa được dự án áp dụng.

## 7. Thiết kế test theo luồng dữ liệu từng bước

### Bước 1: xác định dữ liệu cần theo dõi

Chọn biến hoặc trường có ảnh hưởng đến hành vi: số dư, tổng tiền, trạng thái, quyền, hạn mức, ID, cờ xác thực, phiên bản dữ liệu hoặc kết quả tính toán.

Ưu tiên dữ liệu:

- Được tạo ở một bước và sử dụng ở nhiều bước.
- Được cập nhật trong nhiều nhánh.
- Có thể bị ghi đè hoặc lưu nhầm.
- Được truyền qua nhiều hàm hoặc dịch vụ.
- Có tác động tài chính, bảo mật hoặc trạng thái quan trọng.

### Bước 2: liệt kê definition và use

Với mỗi biến, ghi các vị trí gán, cập nhật, đọc trong biểu thức, đọc trong điều kiện và truyền sang thành phần khác. Đừng chỉ nhìn vào tên biến; hãy theo dõi dữ liệu thực tế và alias nếu có.

### Bước 3: xác định điểm kill/redefinition

Tìm nơi biến bị gán lại, đối tượng bị thay thế, dữ liệu bị xóa hoặc giá trị không còn hợp lệ. Điểm này chia các DU path và có thể làm definition trước không còn tới được use sau.

### Bước 4: dựng CFG hoặc sơ đồ luồng dữ liệu

Vẽ các nhánh, vòng lặp, return, exception và điểm gọi hàm liên quan. Đánh dấu definition và use trên node hoặc edge phù hợp.

### Bước 5: xác định DU pair và đường đi khả thi

Liệt kê definition nào có thể tới use nào mà không bị ghi đè. Loại các đường đi không thể xảy ra theo điều kiện đã xác nhận, nhưng ghi rõ lý do.

### Bước 6: chọn tiêu chí bao phủ theo rủi ro

All-defs có thể phù hợp để rà soát ban đầu. All-uses phù hợp khi cần kiểm tra mọi use của giá trị quan trọng. All-DU-paths có thể dùng cho logic nhỏ, nhạy cảm hoặc có số đường đi giới hạn. Không cần áp dụng tiêu chí mạnh nhất cho toàn bộ hệ thống nếu chi phí không tương xứng.

### Bước 7: tạo dữ liệu và test path

Chọn đầu vào làm cho đường đi cần kiểm tra xảy ra. Với p-use, cần điều khiển kết quả điều kiện; với c-use, cần xác minh giá trị được truyền vào phép tính hoặc thao tác.

### Bước 8: viết expected result và assertion

Kiểm tra giá trị cuối, dữ liệu lưu, trạng thái, lời gọi phụ thuộc và những tác động không được xảy ra. Expected result nên dựa trên quy tắc độc lập với logic đang kiểm thử.

### Bước 9: chạy, truy vết và ghi khoảng trống

Ghi test ID, DU pair hoặc đường đi, dữ liệu, kết quả, bằng chứng và yêu cầu liên quan. Những DU pair không thể thực thi cần được ghi nhận là infeasible hoặc ngoài phạm vi với lý do, không âm thầm tính như đã bao phủ.

## 8. Kiểm thử luồng dữ liệu qua nhánh và vòng lặp

### 8.1. Nhánh điều kiện

Một definition có thể tới những use khác nhau tùy nhánh. Ví dụ biến `discount` có giá trị mặc định hoặc giá trị từ coupon. Test phải đi qua cả nhánh có coupon và không coupon để xác minh đúng definition được dùng.

Nếu nhiều điều kiện cùng ảnh hưởng tới việc cập nhật biến, hãy kết hợp bảng quyết định hoặc pairwise để chọn tổ hợp. Data-flow testing chỉ ra dữ liệu nào được truyền; bảng quyết định giúp xác định các điều kiện làm thay đổi nhánh.

### 8.2. Vòng lặp không chạy lần nào

Với vòng lặp có thể chạy 0 lần, cần kiểm tra biến đầu ra vẫn có giá trị đúng khi thân vòng lặp không chạy.

```javascript
function sumPrices(items) {
  let total = 0;
  for (const item of items) {
    total += item.price;
  }
  return total;
}
```

Test mảng rỗng xác minh D1 (`total=0`) đi tới use ở `return` mà không có definition trong vòng lặp.

### 8.3. Vòng lặp chạy một lần và nhiều lần

Test một phần tử xác minh definition trong thân vòng lặp có thể tới use sau vòng lặp. Test nhiều phần tử xác minh mỗi lần cập nhật dùng giá trị tích lũy từ lần trước và không bị reset sai.

| Test | Dữ liệu | Kết quả mong đợi |
|---|---|---:|
| DF-SUM-01 | `[]` | 0 |
| DF-SUM-02 | `[100]` | 100 |
| DF-SUM-03 | `[100, 200]` | 300 |
| DF-SUM-04 | `[100, 200, 300]` | 600 |

### 8.4. Vòng lặp và DU path

Một vòng lặp có thể tạo ra nhiều đường đi DU tùy số lần lặp. Nếu yêu cầu không cần chứng minh mọi số lần lặp, có thể chọn 0, 1, 2 và giá trị lớn theo rủi ro, đồng thời kiểm tra biên số phần tử. Nếu cần all-DU-paths theo một định nghĩa chính thức, phải xác định rõ cách giới hạn vòng lặp để tập đường đi hữu hạn.

## 9. Theo dõi dữ liệu qua hàm và thành phần

Trong hệ thống nhiều lớp, definition và use có thể nằm ở các hàm hoặc dịch vụ khác nhau.

Ví dụ luồng xử lý đơn hàng:

```text
API nhận items
  -> OrderService tính subtotal
  -> PromotionService định nghĩa discount
  -> PricingService cập nhật payable
  -> PaymentService sử dụng payable để tạo giao dịch
  -> OrderRepository lưu trạng thái và số tiền
```

Một giá trị có thể bị đổi tên, chuyển kiểu hoặc đóng gói trong object giữa các bước. Cần truy vết theo ý nghĩa dữ liệu, không chỉ theo tên biến cục bộ.

### 9.1. Tham số và giá trị trả về

Khi một hàm nhận tham số, tham số được xem là definition tại điểm vào hàm. Khi hàm trả về, giá trị trả về trở thành dữ liệu được caller sử dụng. Test cần xác minh:

- Caller truyền đúng giá trị.
- Callee đọc đúng tham số.
- Kết quả trả về đúng.
- Caller sử dụng đúng kết quả và không dùng biến cũ.

### 9.2. Alias và tham chiếu đối tượng

Hai biến có thể tham chiếu cùng một đối tượng. Một cập nhật qua alias có thể làm thay đổi dữ liệu mà biến kia đọc được. Điều này có thể gây lỗi nếu nhóm nghĩ hai biến độc lập.

Ví dụ:

```javascript
const original = { status: "PENDING" };
const alias = original;
alias.status = "APPROVED";
console.log(original.status); // "APPROVED"
```

Test cần xác định hành vi chia sẻ tham chiếu là có chủ đích hay không. Nếu cần snapshot độc lập, phải kiểm tra sao chép sâu/nông theo hợp đồng.

### 9.3. Dữ liệu lưu trữ và cache

Một definition có thể xảy ra khi đọc DB; một cập nhật khác có thể được ghi vào DB nhưng cache vẫn giữ giá trị cũ. Khi use sau đọc cache, kết quả có thể lỗi thời.

Test nên kiểm tra:

- Sau cập nhật, use tiếp theo đọc phiên bản mới theo chính sách nhất quán.
- Cache bị invalidation hoặc cập nhật đúng.
- Callback đến trễ không ghi đè phiên bản mới.
- Xung đột phiên bản được phát hiện và xử lý.

### 9.4. Biến toàn cục và trạng thái dùng chung

Biến toàn cục, singleton hoặc shared cache có thể giữ giá trị giữa các test. Một test có thể vô tình phụ thuộc vào definition của test trước. Cần khởi tạo fixture xác định, kiểm tra reset và chạy test độc lập hoặc song song để phát hiện rò rỉ trạng thái.

## 10. Phân tích các chuỗi định nghĩa-sử dụng đáng ngờ

Một số chuỗi sự kiện có thể là dấu hiệu cần điều tra:

| Chuỗi | Ý nghĩa | Rủi ro có thể có |
|---|---|---|
| Define → Use (D-U) | Giá trị được tạo rồi sử dụng | Chuỗi bình thường; vẫn cần xác minh giá trị đúng |
| Define → Define (D-D) | Gán lại trước khi dùng giá trị trước | Dead store hoặc ghi đè ngoài ý muốn |
| Define → Kill (D-K) | Giá trị mất hiệu lực trước khi được dùng | Tài nguyên/dữ liệu bị bỏ đi; có thể là dọn dẹp hợp lệ |
| Use → Define (U-D) | Đọc rồi mới gán giá trị mới | Có thể hợp lệ nếu có definition trước đó; nguy hiểm nếu không có |
| Use không có definition tới được | Không có nguồn giá trị hợp lệ trên đường đi | Dùng biến chưa khởi tạo hoặc phụ thuộc trạng thái ngoài dự kiến |

Các chuỗi này là tín hiệu phân tích, không tự động là lỗi. Ví dụ, gán lại một biến có thể là cập nhật cần thiết; kill một file handle sau khi dùng là hành vi đúng. Cần đối chiếu với quy tắc và phạm vi biến.

## 11. Ví dụ lỗi và cách tạo test phát hiện

### 11.1. Giá trị chưa khởi tạo trong nhánh

**Lỗi:** `discount` chỉ được gán khi coupon hợp lệ nhưng luôn được sử dụng sau điều kiện.

**Test cần có:**

- Coupon hợp lệ: discount bằng giá trị coupon.
- Coupon không hợp lệ: discount bằng 0 theo quy tắc.

**Assertion:** `payable` bằng subtotal trừ discount; không trả `NaN`, `undefined` hoặc giá trị mặc định ngoài hợp đồng.

### 11.2. Giá trị cũ được lưu sau cập nhật

**Lỗi:** tính `newBalance` đúng nhưng gọi repository bằng `oldBalance`.

**Test cần có:** số dư ban đầu khác số dư mới rõ ràng, ví dụ 1.000.000 và rút 200.000.

**Assertion:** repository nhận 800.000; dữ liệu sau lưu bằng 800.000; phản hồi cũng thể hiện số dư mới.

### 11.3. Ghi đè trước khi use

**Lỗi:** tính `totalAfterDiscount` rồi gán lại bằng `subtotal` trước khi lưu.

**Test cần có:** đầu vào có discount khác 0 để phân biệt hai giá trị.

**Assertion:** hóa đơn lưu tổng sau giảm giá theo quy tắc, không phải subtotal ban đầu.

### 11.4. Không cập nhật biến trên mọi nhánh

**Lỗi:** một nhánh tính phí mới, nhánh khác để lại giá trị từ lần xử lý trước trong đối tượng dùng chung.

**Test cần có:** chạy lần lượt trường hợp được miễn phí rồi trường hợp phải trả phí trên cùng một đối tượng nếu thiết kế cho phép tái sử dụng.

**Assertion:** lần chạy thứ hai không kế thừa fee của lần đầu; dữ liệu mỗi đơn được cô lập.

### 11.5. Cập nhật sai thứ tự trong luồng bất đồng bộ

**Lỗi:** yêu cầu A bắt đầu trước nhưng hoàn tất sau yêu cầu B và ghi đè kết quả mới hơn.

**Test cần có:** điều khiển thứ tự hoàn tất A/B bằng fake clock, promise hoặc test double; không phụ thuộc delay ngẫu nhiên.

**Assertion:** kết quả cuối tuân theo version hoặc chính sách ưu tiên đã xác nhận; callback lỗi thời không ghi đè dữ liệu mới.

## 12. Kết hợp data-flow testing với các kỹ thuật thiết kế khác

Data-flow testing tập trung vào vòng đời giá trị. Các kỹ thuật khác giúp chọn đầu vào và tổ hợp để đi qua những DU path có ý nghĩa.

| Kỹ thuật | Cách kết hợp |
|---|---|
| Phân lớp tương đương | Chọn giá trị đại diện để tạo definition/use trong từng lớp dữ liệu |
| Giá trị biên | Kiểm tra DU path tại ngưỡng, ví dụ số dư vừa đủ hoặc vượt một đơn vị |
| Bảng quyết định | Chọn tổ hợp điều kiện làm thay đổi definition được dùng |
| Chuyển trạng thái | Theo dõi dữ liệu khi đối tượng chuyển từ Pending sang Approved/Cancelled |
| Pairwise/t-wise | Chọn tổ hợp cấu hình ảnh hưởng đến nguồn và use của dữ liệu |
| Kiểm thử dựa trên rủi ro | Ưu tiên giá trị tiền, quyền, định danh, trạng thái và dữ liệu có thể ghi đè |
| Mutation testing | Thử thay đổi phép gán hoặc biến được sử dụng để xem test có phát hiện sai lệch không |

Ví dụ, với biến `discount`, bảng quyết định xác định các tổ hợp coupon và membership; data-flow analysis xác định definition nào đi tới phép tính `payable`; boundary testing chọn giá trị coupon bằng 0, bằng subtotal và lớn hơn subtotal nếu các trường hợp đó thuộc miền cần kiểm tra.

## 13. Expected result và truy vết DU

Một test luồng dữ liệu tốt nên ghi rõ không chỉ dữ liệu đầu vào và đầu ra, mà còn DU pair hoặc chuỗi definition-use mục tiêu.

| Thuộc tính | Nội dung ví dụ |
|---|---|
| Test ID | DF-ATM-01 |
| Yêu cầu | Khi số dư đủ, giao dịch rút tiền cập nhật và lưu số dư mới |
| Biến theo dõi | `currentBalance` |
| Definition | D1: nhận số dư ban đầu; D2: gán số dư sau rút |
| Use | U1: điều kiện đủ tiền; U2: lưu số dư; U3: trả kết quả |
| DU path | D1 → U1 → U2 (phép trừ) → D2 → U3 (save/response) |
| Đầu vào | Số dư 1.000.000; số tiền rút 200.000 |
| Expected result | Giao dịch thành công; số dư sau rút là 800.000 |
| Assertion | Giá trị truyền vào repository và dữ liệu lưu đều bằng 800.000 |
| Bằng chứng | Request ID, transaction ID, bản ghi sau lưu và log phù hợp |

Nếu một test bao phủ nhiều DU pair, có thể liệt kê nhiều pair trong cùng test. Nếu một DU pair cần các điều kiện thiết lập khác nhau, tách test để kết quả dễ hiểu và dễ truy vết.

## 14. Giới hạn và lưu ý khi áp dụng

- **Đường đi không khả thi:** một DU path có thể tồn tại trong CFG nhưng điều kiện logic khiến nó không thể xảy ra. Cần chứng minh tính bất khả thi thay vì cố tạo dữ liệu giả.
- **Vòng lặp:** all-DU-paths có thể không hữu hạn nếu cho phép lặp tùy ý. Phải xác định giới hạn đường đi hoặc tiêu chí phù hợp.
- **Alias và con trỏ:** nhiều tên có thể tham chiếu cùng vùng dữ liệu; phân tích tĩnh đơn giản có thể bỏ sót definition/use gián tiếp.
- **Dữ liệu ngoài tiến trình:** DB, cache, message broker hoặc dịch vụ ngoài có vòng đời và thứ tự cập nhật riêng; cần test tích hợp và quan sát phiên bản.
- **Concurrency:** hai luồng có thể xen kẽ definition/use; cần xác định thứ tự hoặc bất biến đồng thời.
- **Tính toán phân tán:** không phải mọi lần đọc đều thấy ngay cập nhật mới nếu hệ thống dùng eventual consistency. Expected result cần theo hợp đồng nhất quán.
- **Mã sinh hoặc reflection:** công cụ coverage có thể không theo dõi chính xác mọi luồng dữ liệu động. Cần kết hợp phân tích mã, log và test hộp đen.

Data-flow testing không thay thế kiểm thử nghiệp vụ hoặc kiểm thử tích hợp. Nó cung cấp một góc nhìn cấu trúc để tìm các đường đi giá trị dễ sai và tăng độ sâu của test.

## 15. Checklist thiết kế kiểm thử luồng dữ liệu

Trước khi hoàn tất bộ test, hãy kiểm tra:

- Đã xác định biến hoặc dữ liệu quan trọng cần theo dõi chưa?
- Đã liệt kê các definition, c-use và p-use chưa?
- Đã xác định điểm ghi đè, kill hoặc hết hiệu lực chưa?
- Có use nào không có definition hợp lệ trên đường đi không?
- Có definition nào bị ghi đè trước khi dùng không?
- Mọi DU pair quan trọng đã có test path chưa?
- Đã chọn tiêu chí all-defs, all-uses hoặc all-DU-paths theo rủi ro chưa?
- Đã kiểm tra cả nhánh đúng/sai và vòng lặp 0, 1, nhiều lần khi phù hợp chưa?
- Đã kiểm tra dữ liệu qua tham số, giá trị trả về, DB, cache và callback chưa?
- Assertion có xác minh đúng giá trị được dùng/lưu, không chỉ status code không?
- Có kiểm tra dữ liệu cũ, cập nhật đồng thời và sự kiện đến muộn không?
- Các DU path không khả thi hoặc ngoài phạm vi có lý do được ghi lại không?
- Test ID, yêu cầu, DU pair, expected result và bằng chứng có liên kết không?

## 16. Tự kiểm tra kiến thức

1. Definition và use khác nhau thế nào? Một phép gán như `x = x + 1` có thể vừa là use vừa là definition không?
2. C-use và p-use khác nhau ở đâu?
3. Vì sao đường đi từ definition D1 tới use U1 không còn là DU path nếu có definition D2 của cùng biến nằm giữa?
4. All-defs khác all-uses như thế nào?
5. Vì sao test với một phần tử có thể không phát hiện lỗi reset biến tích lũy trong vòng lặp?
6. Một test có statement coverage 100% nhưng lưu số dư cũ. Cần bổ sung bằng chứng gì để phát hiện lỗi?
7. Khi nào cần kiểm tra callback cũ hoặc cập nhật đồng thời?

**Gợi ý trả lời:**

1. Definition tạo hoặc cập nhật giá trị; use đọc giá trị. `x = x + 1` đọc giá trị cũ của `x` ở vế phải và định nghĩa giá trị mới ở vế trái.
2. C-use dùng giá trị trong phép tính/thao tác; p-use dùng giá trị trong điều kiện quyết định đường đi.
3. Vì D2 thay thế giá trị do D1 tạo ra; use sau D2 nhận giá trị mới, không còn nhận definition D1 trên đường đi đó.
4. All-defs yêu cầu mỗi definition tới ít nhất một use; all-uses yêu cầu mọi DU pair khả thi được thực thi.
5. Với một phần tử, reset trong mỗi vòng lặp vẫn tạo tổng đúng. Từ hai phần tử trở lên, mỗi vòng reset làm mất kết quả tích lũy trước đó.
6. Kiểm tra DU pair từ definition số dư mới tới use trong repository, assertion giá trị truyền vào và xác minh bản ghi thực tế sau lưu.
7. Khi có xử lý bất đồng bộ, retry, cache hoặc nhiều yêu cầu cùng cập nhật một dữ liệu; cần xác minh giá trị cũ không ghi đè dữ liệu mới.

## 17. Ghi nhớ về định nghĩa và sử dụng dữ liệu

- Definition tạo hoặc cập nhật giá trị; use đọc giá trị; redefinition có thể làm definition trước không còn tới được use sau.
- C-use xuất hiện trong phép tính/thao tác; p-use xuất hiện trong điều kiện rẽ nhánh.
- DU pair nối một definition với một use trên đường đi không có definition khác của cùng biến xen giữa.
- All-defs, all-uses và all-DU-paths cung cấp mức bao phủ ngày càng chi tiết trong cùng mô hình.
- Kiểm thử cần phát hiện use trước khi định nghĩa, giá trị cũ, ghi đè sai và cập nhật thiếu ở một nhánh.
- Theo dõi giá trị qua vòng lặp, hàm, tham chiếu, DB, cache và callback khi chúng thuộc luồng dữ liệu.
- Coverage chỉ có ý nghĩa khi đi cùng expected result, assertion, rủi ro và truy vết yêu cầu.
